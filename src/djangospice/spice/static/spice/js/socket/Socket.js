
/**
 * Socket
 *
 * Native WebSocket transport service.
 *
 * Responsibilities:
 * - Establish and manage the WebSocket connection.
 * - Automatically reconnect when the connection is lost.
 * - Send and receive JSON messages.
 * - Dispatch socket events to registered listeners.
 * - Participate in the application service lifecycle.
 */

const DEFAULT_OPTIONS = {
    path: "/ws/realtime/",
    host: null,
    port: null,
    protocol: null,
    reconnect: true,
    reconnectDelay: 1000,
    maxReconnectDelay: 30000,
    maxRetries: Infinity,
};

export class Socket {
    constructor(options = {}) {
        this.options = {
            ...DEFAULT_OPTIONS,
            ...options,
            maxRetries: options.maxRetries === null
                ? Infinity
                : options.maxRetries ?? DEFAULT_OPTIONS.maxRetries,
        };

        this.app = null;

        this.listeners = new Map();
        this.socket = null;
        this.status = "disconnected";

        this.retries = 0;
        this.reconnectTimer = null;
        this.connectionPromise = null;
        this.settleConnection = null;

        this.manualDisconnect = false;
        this.generation = 0;
        this.initialized = false;
    }

    // Lifecycle

    initialize(app) {
        if (this.initialized) {
            return this;
        }

        this.app = app;
        this.initialized = true;

        if (app.enableSocket === false) {
            this.log("info", "Connection disabled.");
            return this;
        }

        this.connect().catch((error) => {
            this.reportError(error, "connection");
        });

        return this;
    }

    destroy() {
        this.disconnect();

        this.listeners.clear();
        this.retries = 0;

        this.app = null;
        this.initialized = false;

        return this;
    }

    reportError(error, source = "socket") {
        this.log("error", `${source} error.`, error);

        if (typeof this.app?.handleError === "function") {
            this.app.handleError(error, {
                source: `realtime:${source}`,
            });
        }
    }

    // Configuration

    configure(options = {}) {
        if (
            !options ||
            typeof options !== "object" ||
            Array.isArray(options)
        ) {
            throw new TypeError(
                "Socket: options must be an object."
            );
        }

        this.options = {
            ...this.options,
            ...options,
            maxRetries: options.maxRetries === null
                ? Infinity
                : options.maxRetries ?? this.options.maxRetries,
        };

        return this;
    }

    getUrl() {
        const {
            path,
            host,
            port,
            protocol,
        } = this.options;

        if (typeof path !== "string" || !path.trim()) {
            throw new TypeError(
                "Socket: path must be a non-empty string."
            );
        }

        const location = globalThis.location;

        if (!location) {
            throw new Error(
                "Socket: browser location is unavailable."
            );
        }

        const url = new URL(path, location.href);

        url.protocol = protocol || (
            location.protocol === "https:"
                ? "wss:"
                : "ws:"
        );

        if (host) {
            url.hostname = host;
        }

        if (port !== null && port !== undefined) {
            url.port = String(port);
        }

        if (!["ws:", "wss:"].includes(url.protocol)) {
            throw new TypeError(
                "Socket: URL must use ws:// or wss://."
            );
        }

        return url.toString();
    }

    // Connection

    connect() {
        const WebSocketClass = globalThis.WebSocket;

        if (!WebSocketClass) {
            return Promise.reject(
                new Error(
                    "Socket: WebSocket is not supported."
                )
            );
        }

        if (this.socket?.readyState === WebSocketClass.OPEN) {
            return Promise.resolve(this);
        }

        if (this.connectionPromise) {
            return this.connectionPromise;
        }

        if (this.socket?.readyState === WebSocketClass.CLOSING) {
            return Promise.reject(
                new Error(
                    "Socket: previous connection is closing."
                )
            );
        }

        this.manualDisconnect = false;
        this.clearReconnectTimer();

        const generation = ++this.generation;

        this.setStatus("connecting");

        let socket;

        try {
            socket = new WebSocketClass(this.getUrl());
            this.socket = socket;
        } catch (error) {
            this.socket = null;

            this.setStatus("disconnected", error);
            this.emit("error", error);

            this.scheduleReconnect();

            return Promise.reject(error);
        }

        this.connectionPromise = new Promise((resolve, reject) => {
            let settled = false;

            const settle = (callback, value) => {
                if (settled) {
                    return;
                }

                settled = true;

                if (this.generation === generation) {
                    this.connectionPromise = null;
                    this.settleConnection = null;
                }

                callback(value);
            };

            this.settleConnection = (error) => {
                settle(reject, error);
            };

            socket.addEventListener("open", (event) => {
                if (generation !== this.generation) {
                    return;
                }

                const wasReconnecting = this.retries > 0;

                this.retries = 0;

                this.setStatus("connected", event);
                this.emit("open", event);

                this.log(
                    "info",
                    wasReconnecting
                        ? "Connection restored."
                        : "Connected."
                );

                if (wasReconnecting) {
                    this.emit("reconnected", event);
                }

                settle(resolve, this);
            });

            socket.addEventListener("message", (event) => {
                if (generation !== this.generation) {
                    return;
                }

                this.handleMessage(event);
            });

            socket.addEventListener("error", (event) => {
                if (generation !== this.generation) {
                    return;
                }

                this.emit("error", event);
            });

            socket.addEventListener("close", (event) => {
                if (generation !== this.generation) {
                    return;
                }

                this.socket = null;

                this.setStatus("disconnected", event);
                this.emit("close", event);

                this.log(
                    "info",
                    `Disconnected (code: ${event.code}).`
                );

                settle(
                    reject,
                    new Error(
                        `Socket: connection closed (${event.code}).`
                    )
                );

                if (!this.manualDisconnect) {
                    this.scheduleReconnect();
                }
            });
        });

        return this.connectionPromise;
    }

    disconnect(code = 1000, reason = "Client disconnected") {
        this.manualDisconnect = true;

        this.clearReconnectTimer();

        this.generation++;

        this.settleConnection?.(
            new Error("Socket: connection cancelled.")
        );

        this.connectionPromise = null;
        this.settleConnection = null;

        const socket = this.socket;

        this.socket = null;

        if (
            socket &&
            globalThis.WebSocket &&
            socket.readyState !== globalThis.WebSocket.CLOSED &&
            socket.readyState !== globalThis.WebSocket.CLOSING
        ) {
            socket.close(code, reason);
        }

        this.setStatus("disconnected");

        return this;
    }

    // Messaging

    send(event, data = {}) {
        if (
            !this.socket ||
            !globalThis.WebSocket ||
            this.socket.readyState !== globalThis.WebSocket.OPEN
        ) {
            return false;
        }

        try {
            const payload = JSON.stringify({
                event,
                data,
            });

            if (payload === undefined) {
                throw new TypeError(
                    "Socket: message could not be serialized."
                );
            }

            this.socket.send(payload);

            return true;
        } catch (error) {
            this.emit("error", error);

            return false;
        }
    }

    handleMessage(message) {
        let data;

        try {
            data = JSON.parse(message.data);
        } catch {
            this.emit("message", message.data);
            return;
        }

        this.emit("message", data);

        if (
            data &&
            typeof data === "object" &&
            typeof data.event === "string"
        ) {
            // Notify direct socket subscribers.
            this.emit(data.event, data.data);

            // Publish to the application event bus.
            this.app?.events?.emit(data.event, data.data);
        }
    }

    log(level, message, ...args) {
        const prefix = "Djangospice Socket:";

        console[level]?.(prefix, message, ...args);
    }

    // Events

    on(event, callback) {
        if (typeof event !== "string" || !event) {
            throw new TypeError(
                "Socket: event must be a non-empty string."
            );
        }

        if (typeof callback !== "function") {
            throw new TypeError(
                "Socket: listener must be a function."
            );
        }

        if (!this.listeners.has(event)) {
            this.listeners.set(event, new Set());
        }

        this.listeners.get(event).add(callback);

        return this;
    }

    once(event, callback) {
        if (typeof callback !== "function") {
            throw new TypeError(
                "Socket: listener must be a function."
            );
        }

        const wrapper = (...args) => {
            this.off(event, wrapper);
            callback(...args);
        };

        wrapper.originalCallback = callback;

        return this.on(event, wrapper);
    }

    off(event, callback) {
        const callbacks = this.listeners.get(event);

        if (!callbacks) {
            return this;
        }

        if (callback) {
            for (const listener of callbacks) {
                if (
                    listener === callback ||
                    listener.originalCallback === callback
                ) {
                    callbacks.delete(listener);
                }
            }

            if (callbacks.size === 0) {
                this.listeners.delete(event);
            }
        } else {
            this.listeners.delete(event);
        }

        return this;
    }

    emit(event, ...args) {
        const callbacks = this.listeners.get(event);

        if (!callbacks) {
            return this;
        }

        for (const callback of [...callbacks]) {
            try {
                callback(...args);
            } catch (error) {
                this.reportError(error, `listener:${event}`);
            }
        }

        return this;
    }

    // Reconnection

    scheduleReconnect() {
        const {
            reconnect,
            reconnectDelay,
            maxReconnectDelay,
            maxRetries,
        } = this.options;

        if (
            this.manualDisconnect ||
            !reconnect ||
            this.reconnectTimer !== null
        ) {
            return;
        }

        if (this.retries >= maxRetries) {
            this.emit("reconnect_failed", {
                attempts: this.retries,
            });

            return;
        }

        const delay = Math.min(
            reconnectDelay * Math.pow(2, this.retries),
            maxReconnectDelay
        );

        this.retries++;

        this.log(
            "info",
            `Reconnecting (attempt ${this.retries + 1}) in ${delay}ms.`
        );

        this.setStatus("reconnecting", {
            attempt: this.retries,
            delay,
        });

        this.reconnectTimer = globalThis.setTimeout(() => {
            this.reconnectTimer = null;

            this.connect().catch(() => {
                // A failed connection schedules the next attempt.
            });
        }, delay);
    }

    clearReconnectTimer() {
        if (this.reconnectTimer !== null) {
            globalThis.clearTimeout(this.reconnectTimer);
            this.reconnectTimer = null;
        }
    }

    // Status

    setStatus(status, details = null) {
        const previousStatus = this.status;

        this.status = status;

        const payload = {
            status,
            previousStatus,
            details,
        };

        this.emit("status", payload);

        if (previousStatus !== status) {
            this.emit(status, payload);
        }

        return this;
    }

    // State

    get connected() {
        return (
            !!this.socket &&
            !!globalThis.WebSocket &&
            this.socket.readyState === globalThis.WebSocket.OPEN
        );
    }

    get connecting() {
        return this.status === "connecting";
    }
}

export { DEFAULT_OPTIONS };
