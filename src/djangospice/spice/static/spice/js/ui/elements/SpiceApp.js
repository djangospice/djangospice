
import {
    resolveConfig,
    emit,
} from "../utils/config.js";


/**
 * Attributes that can affect inherited application configuration.
 *
 * Both Spice configuration attributes and HTMX configuration
 * attributes are observed so changes can be announced.
 */
const OBSERVED_ATTRIBUTES = [
    "target",
    "select",
    "swap",
    "transition",
    "preload",
    "push-url",

    "hx-target",
    "hx-select",
    "hx-swap",
    "hx-push-url",
    "hx-boost",
    "hx-sync",
    "hx-indicator",
    "hx-confirm",
];


export class SpiceApp extends HTMLElement {
    static get observedAttributes() {
        return OBSERVED_ATTRIBUTES;
    }

    constructor() {
        super();

        this._connected = false;
    }

    /**
     * Resolve the effective application configuration.
     */
    get config() {
        return resolveConfig(this);
    }

    /**
     * Whether the custom element is currently connected.
     */
    get initialized() {
        return this._connected;
    }

    connectedCallback() {
        if (this._connected) return;

        this._connected = true;

        emit(this, "spice:app:connected", {
            element: this,
            config: this.config,
        });
    }

    disconnectedCallback() {
        if (!this._connected) return;

        this._connected = false;

        emit(this, "spice:app:disconnected", {
            element: this,
        });
    }

    attributeChangedCallback(name, oldValue, newValue) {
        if (oldValue === newValue || !this._connected) return;

        emit(this, "spice:app:config-changed", {
            element: this,
            attribute: name,
            oldValue,
            newValue,
            config: this.config,
        });
    }

    /**
     * Resolve the effective configuration for a descendant.
     */
    resolveConfig(element) {
        if (!element || !this.contains(element)) {
            throw new TypeError(
                "The supplied element must belong to this spice-app."
            );
        }

        return resolveConfig(element);
    }
}
