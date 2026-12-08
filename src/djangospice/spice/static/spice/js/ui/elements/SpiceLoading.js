
import {
    emit,
    ROUTER_EVENTS,
} from "../utils/config.js";


const REQUEST_ERROR_EVENTS = [
    "htmx:sendError",
    "htmx:timeout",
    "htmx:sendAbort",
    "htmx:responseError",
];


export class SpiceLoading extends HTMLElement {
    constructor() {
        super();

        this.requests = new Set();
        this.fallbackRequestCount = 0;

        this._connected = false;

        this.onBeforeRequest = this.handleBeforeRequest.bind(this);
        this.onAfterRequest = this.handleAfterRequest.bind(this);
        this.onRequestError = this.handleRequestError.bind(this);
    }

    connectedCallback() {
        if (this.hasAttribute("data-initialized")) return;

        this.setAttribute("data-initialized", "true");

        this._connected = true;

        this.style.display = "none";

        this.registerListeners();
    }

    disconnectedCallback() {
        this.removeListeners();

        this._connected = false;

        this.requests.clear();
        this.fallbackRequestCount = 0;

        this.style.display = "none";
        this.classList.remove("loading", "active");

        this.removeAttribute("data-initialized");
    }

    registerListeners() {
        const doc = this.ownerDocument;

        doc.addEventListener(
            "htmx:beforeRequest",
            this.onBeforeRequest
        );

        doc.addEventListener(
            "htmx:afterRequest",
            this.onAfterRequest
        );

        REQUEST_ERROR_EVENTS.forEach(event => {
            doc.addEventListener(event, this.onRequestError);
        });
    }

    removeListeners() {
        const doc = this.ownerDocument;

        doc.removeEventListener(
            "htmx:beforeRequest",
            this.onBeforeRequest
        );

        doc.removeEventListener(
            "htmx:afterRequest",
            this.onAfterRequest
        );

        REQUEST_ERROR_EVENTS.forEach(event => {
            doc.removeEventListener(event, this.onRequestError);
        });
    }

    matchesRequest(detail) {
        const trigger = detail?.elt || detail?.requestConfig?.elt;
        const actualTarget = detail?.target;

        const scope = this.getAttribute("scope");
        const selector = this.getAttribute("target");

        if (scope) {
            if (!trigger) return false;

            try {
                if (!trigger.closest(scope)) return false;
            } catch {
                return false;
            }
        }

        if (!selector) return true;

        try {
            return Boolean(actualTarget?.matches(selector));
        } catch {
            return false;
        }
    }

    getRequestKey(detail) {
        return detail?.xhr || null;
    }

    handleBeforeRequest(event) {
        if (!this._connected) return;

        const detail = event.detail || {};

        if (!this.matchesRequest(detail)) return;

        const key = this.getRequestKey(detail);

        if (key) {
            this.requests.add(key);
        } else {
            this.fallbackRequestCount++;
        }

        this.show();
    }

    handleAfterRequest(event) {
        const detail = event.detail || {};

        if (!this.matchesRequest(detail)) return;

        this.finishRequest(detail);
    }

    handleRequestError(event) {
        const detail = event.detail || {};

        if (!this.matchesRequest(detail)) return;

        this.finishRequest(detail);
    }

    finishRequest(detail) {
        const key = this.getRequestKey(detail);

        if (key) {
            this.requests.delete(key);
        } else if (this.fallbackRequestCount > 0) {
            this.fallbackRequestCount--;
        }

        if (
            this.requests.size === 0 &&
            this.fallbackRequestCount === 0
        ) {
            this.hide();
        }
    }

    show() {
        if (!this._connected) return;

        const wasHidden = this.style.display === "none";

        this.style.display = "";

        this.classList.add("loading", "active");

        if (wasHidden) {
            emit(this, ROUTER_EVENTS.LOADING, {
                element: this,
            });
        }
    }

    hide() {
        if (!this._connected) return;

        const wasVisible = this.style.display !== "none";

        this.style.display = "none";

        this.classList.remove("loading", "active");

        if (wasVisible) {
            emit(this, ROUTER_EVENTS.LOADED, {
                element: this,
            });
        }
    }
}
