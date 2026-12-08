
/**
 * EventBus
 *
 * Lightweight internal publish/subscribe event system.
 */
export class EventBus {
    constructor() {
        this.listeners = new Map();
        this.destroyed = false;
    }

    /**
     * Subscribe to an event.
     *
     * @param {string} event
     * @param {Function} callback
     * @param {object} options
     * @returns {Function} Unsubscribe function
     */
    on(event, callback, { once = false, signal } = {}) {
        this.assertActive();
        this.validateEvent(event);
        this.validateCallback(callback);

        if (signal?.aborted) {
            return () => {};
        }

        const listener = {
            callback,
            once,
        };

        if (!this.listeners.has(event)) {
            this.listeners.set(event, new Set());
        }

        const eventListeners = this.listeners.get(event);

        // Prevent duplicate callback registration.
        if ([...eventListeners].some(
            item => item.callback === callback
        )) {
            return () => this.off(event, callback);
        }

        eventListeners.add(listener);

        const unsubscribe = () => {
            this.off(event, callback);
        };

        signal?.addEventListener("abort", unsubscribe, {
            once: true,
        });

        return unsubscribe;
    }

    /**
     * Subscribe once.
     *
     * @param {string} event
     * @param {Function} callback
     * @returns {Function}
     */
    once(event, callback, options = {}) {
        return this.on(event, callback, {
            ...options,
            once: true,
        });
    }

    /**
     * Remove an event listener.
     *
     * @param {string} event
     * @param {Function} callback
     */
    off(event, callback) {
        const eventListeners = this.listeners.get(event);

        if (!eventListeners) {
            return;
        }

        for (const listener of eventListeners) {
            if (listener.callback === callback) {
                eventListeners.delete(listener);
            }
        }

        if (eventListeners.size === 0) {
            this.listeners.delete(event);
        }
    }

    /**
     * Publish an event.
     *
     * Listeners execute synchronously in registration order.
     *
     * @param {string} event
     * @param {*} payload
     * @returns {boolean} Whether listeners were notified
     */
    emit(event, payload = undefined) {
        this.assertActive();
        this.validateEvent(event);

        const eventListeners = this.listeners.get(event);

        if (!eventListeners?.size) {
            return false;
        }

        // Snapshot protects iteration when listeners unsubscribe
        // or add other listeners during event delivery.
        const snapshot = [...eventListeners];

        for (const listener of snapshot) {
            // A listener might have been removed by an earlier
            // callback in this same emission.
            if (!eventListeners.has(listener)) {
                continue;
            }

            if (listener.once) {
                eventListeners.delete(listener);
            }

            try {
                listener.callback(payload, event);
            } catch (error) {
                this.handleListenerError(error, event);
            }
        }

        if (eventListeners.size === 0) {
            this.listeners.delete(event);
        }

        return true;
    }

    /**
     * Publish an event and await asynchronous listeners.
     *
     * Unlike emit(), this method awaits each listener.
     *
     * @param {string} event
     * @param {*} payload
     * @returns {Promise<boolean>}
     */
    async emitAsync(event, payload = undefined) {
        this.assertActive();
        this.validateEvent(event);

        const eventListeners = this.listeners.get(event);

        if (!eventListeners?.size) {
            return false;
        }

        const snapshot = [...eventListeners];

        for (const listener of snapshot) {
            if (!eventListeners.has(listener)) {
                continue;
            }

            if (listener.once) {
                eventListeners.delete(listener);
            }

            try {
                await listener.callback(payload, event);
            } catch (error) {
                this.handleListenerError(error, event);
            }
        }

        if (eventListeners.size === 0) {
            this.listeners.delete(event);
        }

        return true;
    }

    /**
     * Remove all listeners for an event.
     *
     * @param {string} event
     */
    removeAll(event) {
        if (event) {
            this.listeners.delete(event);
            return;
        }

        this.listeners.clear();
    }

    /**
     * Get listener count.
     *
     * @param {string} event
     */
    listenerCount(event) {
        return this.listeners.get(event)?.size ?? 0;
    }

    /**
     * Validate event name.
     */
    validateEvent(event) {
        if (typeof event !== "string" || !event.trim()) {
            throw new TypeError(
                "EventBus: Event name must be a non-empty string."
            );
        }
    }

    /**
     * Validate callback.
     */
    validateCallback(callback) {
        if (typeof callback !== "function") {
            throw new TypeError(
                "EventBus: Callback must be a function."
            );
        }
    }

    /**
     * Ensure the bus has not been destroyed.
     */
    assertActive() {
        if (this.destroyed) {
            throw new Error(
                "EventBus: Cannot use a destroyed event bus."
            );
        }
    }

    /**
     * Centralized listener error handling.
     */
    handleListenerError(error, event) {
        if (typeof this.onError === "function") {
            this.onError(error, event);
            return;
        }

        console.error(
            `[EventBus] Error in listener for "${event}":`,
            error
        );
    }

    /**
     * Permanently dispose of the event bus.
     */
    destroy() {
        this.removeAll();
        this.destroyed = true;
        this.onError = null;
    }
}
