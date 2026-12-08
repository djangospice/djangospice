
const HTMX_EVENTS = [
    "htmx:beforeRequest",
    "htmx:afterRequest",
    "htmx:beforeSwap",
    "htmx:afterSwap",
    "htmx:load",
    "htmx:beforeCleanupElement",
    "htmx:responseError",
    "htmx:sendError",
    "htmx:timeout",
];

export class HTMX {

    constructor(options = {}) {
        this.options = {
            ...options,
        };

        this.app = null;
        this.document = null;

        this.initialized = false;
        this.destroyed = false;

        this.handlers = new Map();
    }

    /* ---------------------------------------------------------
     * Lifecycle
     * --------------------------------------------------------- */

    initialize(app) {
        if (this.initialized) return this;

        this.app = app ?? null;
        this.document = this.getDocument();
        this.destroyed = false;

        if (!this.document) return this;

        this.registerListeners();

        this.initialized = true;

        this.publish("htmx:integration:initialized", {
            integration: this,
        });

        return this;
    }

    destroy(app = this.app) {
        if (this.destroyed) return;

        if (app) {
            this.app = app;
        }

        for (const [eventName, handler] of this.handlers) {
            this.document?.removeEventListener(
                eventName,
                handler
            );
        }

        this.handlers.clear();

        this.publish("htmx:integration:destroyed", {
            integration: this,
        });

        this.initialized = false;
        this.destroyed = true;

        this.document = null;
        this.app = null;
    }

    /* ---------------------------------------------------------
     * Event Registration
     * --------------------------------------------------------- */

    registerListeners() {
        for (const eventName of HTMX_EVENTS) {
            const handler = event => {
                this.handleHTMXEvent(eventName, event);
            };

            this.handlers.set(eventName, handler);

            this.document.addEventListener(
                eventName,
                handler
            );
        }
    }

    handleHTMXEvent(eventName, event) {
        const detail = event.detail ?? {};
        const target = event.target;

        switch (eventName) {

            case "htmx:beforeRequest":
                this.publish("htmx:before-request", {
                    target,
                    detail,
                    event,
                });
                break;

            case "htmx:afterRequest":
                this.publish("htmx:after-request", {
                    target,
                    detail,
                    event,
                });
                break;

            case "htmx:beforeSwap":
                this.handleBeforeSwap(event);
                break;

            case "htmx:afterSwap":
                this.handleAfterSwap(event);
                break;

            case "htmx:load":
                this.handleLoad(event);
                break;

            case "htmx:beforeCleanupElement":
                this.handleBeforeCleanup(event);
                break;

            case "htmx:responseError":
                this.publish("htmx:response-error", {
                    target,
                    detail,
                    event,
                });
                break;

            case "htmx:sendError":
                this.publish("htmx:send-error", {
                    target,
                    detail,
                    event,
                });
                break;

            case "htmx:timeout":
                this.publish("htmx:timeout", {
                    target,
                    detail,
                    event,
                });
                break;
        }
    }

    /* ---------------------------------------------------------
     * HTMX Lifecycle
     * --------------------------------------------------------- */

    handleBeforeSwap(event) {
        this.publish("htmx:before-swap", {
            target: event.target,
            detail: event.detail ?? {},
            event,
        });
    }

    /**
     * HTMX has swapped content.
     *
     * Keep this event for notifications.
     * DOM initialization is handled by htmx:load.
     */
    handleAfterSwap(event) {
        this.publish("htmx:after-swap", {
            target: event.detail?.target || event.target,
            detail: event.detail ?? {},
            event,
        });
    }

    /**
     * Initialize newly added HTMX content.
     *
     * This preserves the behavior of the original
     * Djangospice implementation.
     */
    handleLoad(event) {
        const root = event.detail?.elt || event.target;

        if (!root) return;

        this.mount(root);

        this.publish("htmx:content-loaded", {
            root,
            event,
        });
    }

    /**
     * Clean up elements before HTMX removes them.
     */
    handleBeforeCleanup(event) {
        const root = event.detail?.elt || event.target;

        if (!root) return;

        this.unmount(root);

        this.publish("htmx:before-cleanup", {
            element: root,
            detail: event.detail ?? {},
            event,
        });
    }

    /* ---------------------------------------------------------
     * Application Lifecycle Delegation
     * --------------------------------------------------------- */

    mount(root) {
        if (!root || !this.app) return;

        this.app.mount(root).catch(error => {
            this.handleError(error, {
                operation: "mount",
                root,
            });
        });
    }

    unmount(root) {
        if (!root || !this.app) return;

        this.app.unmount(root).catch(error => {
            this.handleError(error, {
                operation: "unmount",
                root,
            });
        });
    }

    /* ---------------------------------------------------------
     * Utilities
     * --------------------------------------------------------- */

    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }

    handleError(error, context) {
        if (typeof this.app?.handleError === "function") {
            this.app.handleError(error, context);
            return;
        }

        this.app?.events?.emit("application:error", {
            error,
            context,
        });
    }

    getDocument() {
        return typeof document !== "undefined"
            ? document
            : null;
    }
}
