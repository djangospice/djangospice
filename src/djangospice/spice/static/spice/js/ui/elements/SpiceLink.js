
import {
    resolveConfig,
    copyAttributes,
    processHTMX,
} from "../utils/config.js";


const EXCLUDED_ATTRIBUTES = new Set([
    "id",
    "to",
    "exact",
    "active-class",
    "match-query",
    "data-initialized",
]);


const OBSERVED_ATTRIBUTES = [
    "to",
    "exact",
    "active-class",
    "match-query",
];


export class SpiceLink extends HTMLElement {
    static get observedAttributes() {
        return OBSERVED_ATTRIBUTES;
    }

    constructor() {
        super();

        this._anchor = null;
        this._connected = false;
        this._initializing = false;
    }

    get anchor() {
        return this._anchor;
    }

    get to() {
        return this.getAttribute("to") || "#";
    }

    connectedCallback() {
        if (this._connected) return;

        this._connected = true;

        // Preserve the original initialization contract.
        if (this.hasAttribute("data-initialized")) return;

        this.initialize();
    }

    disconnectedCallback() {
        this._connected = false;
    }

    attributeChangedCallback(name, oldValue, newValue) {
        if (
            oldValue === newValue ||
            !this._connected ||
            this._initializing
        ) {
            return;
        }

        this.refresh();
    }

    initialize() {
        if (this._initializing || !this.isConnected) return;

        if (this.hasAttribute("data-initialized")) return;

        this._initializing = true;

        try {
            const anchor = this.ownerDocument.createElement("a");

            anchor.href = this.to;

            copyAttributes(
                this,
                anchor,
                EXCLUDED_ATTRIBUTES
            );

            anchor.dataset.spiceNavigation = "true";
            anchor.dataset.spiceLink = "true";

            this.syncRouteAttributes(anchor);

            // Move the original content into the anchor.
            while (this.firstChild) {
                anchor.appendChild(this.firstChild);
            }

            this.appendChild(anchor);

            this._anchor = anchor;

            this.setAttribute("data-initialized", "true");

            this.configureAnchor();
        } finally {
            this._initializing = false;
        }
    }

    syncRouteAttributes(anchor = this._anchor) {
        if (!anchor) return;

        if (this.hasAttribute("exact")) {
            anchor.dataset.spiceExact = "true";
        } else {
            delete anchor.dataset.spiceExact;
        }

        const activeClass = this.getAttribute("active-class");

        if (activeClass) {
            anchor.dataset.spiceActiveClass = activeClass;
        } else {
            delete anchor.dataset.spiceActiveClass;
        }

        if (this.hasAttribute("match-query")) {
            anchor.dataset.spiceMatchQuery = "true";
        } else {
            delete anchor.dataset.spiceMatchQuery;
        }
    }

    configureAnchor() {
        const anchor = this._anchor;

        if (!anchor || !this.contains(anchor)) return;

        const config = resolveConfig(this);
        const to = this.to;

        anchor.href = to;

        anchor.setAttribute("hx-get", to);
        anchor.setAttribute("hx-target", config.target);
        anchor.setAttribute("hx-select", config.select);

        anchor.setAttribute(
            "hx-swap",
            config.transition
                ? `${config.swap} transition:true`
                : config.swap
        );

        anchor.setAttribute(
            "hx-push-url",
            config.pushUrl ? "true" : "false"
        );

        if (config.preload) {
            anchor.setAttribute("preload", "mouseover");
        } else {
            anchor.removeAttribute("preload");
        }

        anchor.dataset.spiceNavigation = "true";
        anchor.dataset.spiceLink = "true";
        anchor.dataset.spiceRouterProcessed = "true";

        processHTMX(anchor);
    }

    refresh() {
        if (!this.isConnected) return;

        if (!this._anchor || !this.contains(this._anchor)) {
            this._anchor = null;

            // Do not duplicate content or recreate an anchor
            // when the original initialization marker exists.
            if (this.hasAttribute("data-initialized")) {
                return;
            }

            this.initialize();
            return;
        }

        this.syncRouteAttributes();
        this.configureAnchor();
    }
}
