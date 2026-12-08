
import {
    resolveConfig,
    copyAttributes,
    HTTP_METHODS,
    parseBoolean,
    processHTMX,
} from "../utils/config.js";



const EXCLUDED_ATTRIBUTES = new Set([
    "id",
    "to",
    "method",
    "push-url",
    "data-initialized",
]);


export class SpiceButton extends HTMLElement {
    constructor() {
        super();
    }

    get button() {
        return this.querySelector(":scope > button");
    }

    get to() {
        return this.getAttribute("to");
    }

    get method() {
        return (this.getAttribute("method") || "get").toLowerCase();
    }

    connectedCallback() {
        if (this.hasAttribute("data-initialized")) return;

        // Preserve the original one-time initialization contract.
        this.setAttribute("data-initialized", "true");

        const to = this.to;
        const method = this.method;

        if (!to || !HTTP_METHODS.has(method)) {
            console.error("SpiceButton: Invalid configuration.", this);
            return;
        }

        this.initializeButton(to, method);
    }

    initializeButton(to, method) {
        const button = this.ownerDocument.createElement("button");

        button.type = this.getAttribute("type") || "button";

        copyAttributes(
            this,
            button,
            EXCLUDED_ATTRIBUTES
        );

        button.dataset.spiceNavigation = "true";

        // Move the original content into the native button.
        while (this.firstChild) {
            button.appendChild(this.firstChild);
        }

        this.appendChild(button);

        this.configureButton(button, to, method);
    }

    configureButton(button, to, method) {
        const config = resolveConfig(this);

        const effectivePushUrl = parseBoolean(
            this.getAttribute("push-url"),
            method === "get"
        );

        button.setAttribute(`hx-${method}`, to);
        button.setAttribute("hx-target", config.target);
        button.setAttribute("hx-select", config.select);

        button.setAttribute(
            "hx-swap",
            config.transition
                ? `${config.swap} transition:true`
                : config.swap
        );

        if (method === "get") {
            button.setAttribute(
                "hx-push-url",
                effectivePushUrl ? "true" : "false"
            );
        } else if (effectivePushUrl) {
            button.setAttribute("hx-push-url", "true");
        }

        button.dataset.spiceRouterProcessed = "true";

        processHTMX(button);
    }
}
