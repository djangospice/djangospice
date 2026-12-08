
import {
    normalizePath,
    ROUTER_EVENTS,
    emit,
    getDocument,
    getWindow,
} from "../utils/config.js";


export class Router {
    constructor(options = {}) {
        this.options = {
            linkSelector: "a[data-spice-link]",
            activeClass: "active",
            ...options,
        };

        this.app = null;
        this.document = null;
        this.window = null;

        this.started = false;

        // Avoid emitting the same navigation error more than once.
        this.reportedErrors = new WeakSet();

        this.boundHandlers = {
            beforeRequest: this.handleBeforeRequest.bind(this),
            beforeSwap: this.handleBeforeSwap.bind(this),
            afterSwap: this.handleAfterSwap.bind(this),
            afterRequest: this.handleAfterRequest.bind(this),
            pushedIntoHistory: this.handlePushedIntoHistory.bind(this),
            requestError: this.handleRequestError.bind(this),
            popstate: this.handlePopState.bind(this),
        };
    }

    /**
     * Application lifecycle entry point.
     */
    initialize(app) {
        this.app = app;

        this.document =
            this.options.document ||
            getDocument();

        this.window =
            this.options.window ||
            getWindow(this.document);

        this.start();

        return this;
    }

    /**
     * Start the router.
     */
    start() {
        if (this.started) {
            this.processDocument();
            return this;
        }

        if (!this.document || !this.window) {
            throw new Error(
                "Router requires a browser document and window."
            );
        }

        this.initListeners();

        this.started = true;

        this.processDocument();

        this.publish(
            ROUTER_EVENTS.READY,
            {
                router: this,
                url: this.getCurrentURL(),
            }
        );

        return this;
    }

    /**
     * Stop the router and remove its listeners.
     */
    stop() {
        if (!this.started) {
            return this;
        }

        const doc = this.document;
        const win = this.window;
        const handlers = this.boundHandlers;

        doc.removeEventListener(
            "htmx:beforeRequest",
            handlers.beforeRequest
        );

        doc.removeEventListener(
            "htmx:beforeSwap",
            handlers.beforeSwap
        );

        doc.removeEventListener(
            "htmx:afterSwap",
            handlers.afterSwap
        );

        doc.removeEventListener(
            "htmx:afterRequest",
            handlers.afterRequest
        );

        doc.removeEventListener(
            "htmx:pushedIntoHistory",
            handlers.pushedIntoHistory
        );

        doc.removeEventListener(
            "htmx:responseError",
            handlers.requestError
        );

        doc.removeEventListener(
            "htmx:sendError",
            handlers.requestError
        );

        doc.removeEventListener(
            "htmx:timeout",
            handlers.requestError
        );

        doc.removeEventListener(
            "htmx:sendAbort",
            handlers.requestError
        );

        win.removeEventListener(
            "popstate",
            handlers.popstate
        );

        this.started = false;

        return this;
    }

    /**
     * Application lifecycle destruction.
     */
    destroy() {
        this.stop();

        this.reportedErrors = new WeakSet();

        this.app = null;
        this.document = null;
        this.window = null;

        return this;
    }

    /**
     * Update router options.
     */
    updateOptions(options = {}) {
        this.options = {
            ...this.options,
            ...options,
        };

        if (this.started) {
            this.refreshActiveLinks();
        }

        return this;
    }

    /**
     * Process the current document.
     */
    processDocument() {
        this.refreshActiveLinks();

        return this;
    }

    /**
     * Initialize event listeners.
     */
    initListeners() {
        const doc = this.document;
        const win = this.window;
        const handlers = this.boundHandlers;

        doc.addEventListener(
            "htmx:beforeRequest",
            handlers.beforeRequest
        );

        doc.addEventListener(
            "htmx:beforeSwap",
            handlers.beforeSwap
        );

        doc.addEventListener(
            "htmx:afterSwap",
            handlers.afterSwap
        );

        doc.addEventListener(
            "htmx:afterRequest",
            handlers.afterRequest
        );

        doc.addEventListener(
            "htmx:pushedIntoHistory",
            handlers.pushedIntoHistory
        );

        doc.addEventListener(
            "htmx:responseError",
            handlers.requestError
        );

        doc.addEventListener(
            "htmx:sendError",
            handlers.requestError
        );

        doc.addEventListener(
            "htmx:timeout",
            handlers.requestError
        );

        doc.addEventListener(
            "htmx:sendAbort",
            handlers.requestError
        );

        win.addEventListener(
            "popstate",
            handlers.popstate
        );
    }

    /**
     * Return the current browser URL.
     */
    getCurrentURL() {
        return this.window?.location?.href || null;
    }

    /**
     * Resolve the element that triggered an HTMX request.
     */
    getTriggerElement(detail = {}) {
        return (
            detail.requestConfig?.elt ||
            detail.elt ||
            null
        );
    }

    /**
     * Resolve the actual Spice navigation element.
     *
     * This also supports requests triggered by nested
     * elements inside a navigation link or button.
     */
    getNavigationElement(detail = {}) {
        const trigger = this.getTriggerElement(detail);

        if (!trigger) {
            return null;
        }

        if (trigger.matches?.("[data-spice-navigation]")) {
            return trigger;
        }

        return trigger.closest?.("[data-spice-navigation]") || null;
    }

    /**
     * Determine whether an HTMX request belongs to Router.
     */
    isRouterRequest(detail = {}) {
        return Boolean(
            this.getNavigationElement(detail)
        );
    }

    /**
     * Publish an application-wide router event.
     *
     * The DOM event is useful for HTML integrations.
     * The EventBus event is useful for application services.
     */
    publish(name, detail = {}, target = null) {
        emit(
            target || this.document,
            name,
            detail
        );

        try {
            this.app?.events?.emit(name, detail);
        } catch (error) {
            this.handleError(error, {
                event: name,
                detail,
            });
        }
    }

    /**
     * Dispatch a cancelable navigation event.
     *
     * emit() returns false when a listener prevents
     * the event's default action.
     */
    dispatchCancelable(name, target, detail = {}) {
        const accepted = emit(
            target || this.document,
            name,
            detail,
            {
                cancelable: true,
            }
        );

        if (!accepted) {
            return false;
        }

        try {
            this.app?.events?.emit(name, detail);
        } catch (error) {
            this.handleError(error, {
                event: name,
                detail,
            });
        }

        return true;
    }

    /**
     * Handle errors without breaking router execution.
     */
    handleError(error, context = {}) {
        if (typeof this.app?.handleError === "function") {
            try {
                this.app.handleError(error, context);
                return;
            } catch {
                // Fall through to console reporting.
            }
        }

        console.error(
            "[Router]",
            error,
            context
        );
    }

    /**
     * Notify listeners before navigation begins.
     */
    handleBeforeRequest(event) {
        const detail = event.detail || {};

        const element = this.getNavigationElement(detail);

        if (!element) {
            return;
        }

        const accepted = this.dispatchCancelable(
            ROUTER_EVENTS.BEFORE_NAVIGATE,
            element,
            {
                router: this,
                element,
                target: detail.target,
                xhr: detail.xhr,
                requestConfig: detail.requestConfig,
            }
        );

        if (!accepted) {
            event.preventDefault();
        }
    }

    /**
     * Notify listeners before HTMX swaps navigation content.
     */
    handleBeforeSwap(event) {
        const detail = event.detail || {};

        const element = this.getNavigationElement(detail);

        if (!element) {
            return;
        }

        const accepted = this.dispatchCancelable(
            ROUTER_EVENTS.BEFORE_SWAP,
            element,
            {
                router: this,
                element,
                target: detail.target,
                xhr: detail.xhr,
                requestConfig: detail.requestConfig,
            }
        );

        if (!accepted) {
            event.preventDefault();
        }
    }

    /**
     * Handle successful navigation swaps.
     */
    handleAfterSwap(event) {
        const detail = event.detail || {};

        const element = this.getNavigationElement(detail);

        if (!element) {
            return;
        }

        const target = detail.target || event.target;

        const payload = {
            router: this,
            element,
            target,
            xhr: detail.xhr,
            url: this.getCurrentURL(),
        };

        this.publish(
            ROUTER_EVENTS.AFTER_SWAP,
            payload,
            target
        );

        this.publish(
            ROUTER_EVENTS.NAVIGATE,
            payload,
            target
        );

        this.refreshActiveLinks();
    }

    /**
     * Handle completion of an HTMX request.
     */
    handleAfterRequest(event) {
        const detail = event.detail || {};

        if (!this.getNavigationElement(detail)) {
            return;
        }

        if (detail.failed) {
            this.emitNavigationError(detail);
        }
    }

    /**
     * Handle HTMX request errors.
     */
    handleRequestError(event) {
        const detail = event.detail || {};

        if (!this.getNavigationElement(detail)) {
            return;
        }

        this.emitNavigationError(detail);
    }

    /**
     * Emit a navigation error once per XHR.
     */
    emitNavigationError(detail = {}) {
        const element = this.getNavigationElement(detail);

        if (!element) {
            return;
        }

        const xhr = detail.xhr;

        if (
            xhr &&
            typeof xhr === "object" &&
            this.reportedErrors.has(xhr)
        ) {
            return;
        }

        if (xhr && typeof xhr === "object") {
            this.reportedErrors.add(xhr);
        }

        this.publish(
            ROUTER_EVENTS.NAVIGATION_ERROR,
            {
                router: this,
                element,
                xhr,
                status: xhr?.status,
                error: detail.error,
                failed: detail.failed,
            },
            element
        );
    }

    /**
     * Handle HTMX history updates.
     */
    handlePushedIntoHistory(event) {
        this.refreshActiveLinks();

        this.publish(
            ROUTER_EVENTS.LOCATION_CHANGE,
            {
                router: this,
                url: this.getCurrentURL(),
                source: "htmx",
                detail: event.detail,
            }
        );
    }

    /**
     * Handle browser back and forward navigation.
     */
    handlePopState(event) {
        this.refreshActiveLinks();

        this.publish(
            ROUTER_EVENTS.LOCATION_CHANGE,
            {
                router: this,
                url: this.getCurrentURL(),
                source: "popstate",
                state: event.state,
            }
        );
    }

    /**
     * Refresh active navigation links.
     */
    refreshActiveLinks() {
        if (!this.document || !this.window) {
            return this;
        }

        const currentURL = new URL(
            this.window.location.href
        );

        const currentPath = normalizePath(
            currentURL.pathname
        );

        const selector = this.options.linkSelector;

        let anchors = [];

        try {
            anchors = this.document.querySelectorAll(selector);
        } catch (error) {
            this.handleError(error, {
                operation: "refreshActiveLinks",
                selector,
            });

            return this;
        }

        anchors.forEach(anchor => {
            this.updateActiveLink(
                anchor,
                currentURL,
                currentPath
            );
        });

        return this;
    }

    /**
     * Determine and apply active state to one navigation link.
     */
    updateActiveLink(anchor, currentURL, currentPath) {
        let active = false;

        try {
            const linkURL = new URL(
                anchor.href,
                this.window.location.href
            );

            if (linkURL.origin !== currentURL.origin) {
                active = false;
            } else {
                const linkPath = normalizePath(
                    linkURL.pathname
                );

                const exact =
                    anchor.dataset.spiceExact === "true";

                const matchQuery =
                    anchor.dataset.spiceMatchQuery === "true";

                if (exact) {
                    active = linkPath === currentPath;
                } else {
                    active =
                        linkPath === currentPath ||
                        (
                            linkPath !== "/" &&
                            currentPath.startsWith(`${linkPath}/`)
                        );
                }

                if (
                    active &&
                    matchQuery &&
                    linkURL.search !== currentURL.search
                ) {
                    active = false;
                }
            }
        } catch {
            active = false;
        }

        const activeClass =
            anchor.dataset.spiceActiveClass ||
            this.options.activeClass;

        // Support multiple CSS classes.
        const classes = String(activeClass)
            .split(/\s+/)
            .filter(Boolean);

        classes.forEach(className => {
            anchor.classList.toggle(className, active);
        });

        if (active) {
            anchor.setAttribute("aria-current", "page");
        } else {
            anchor.removeAttribute("aria-current");
        }
    }
}
