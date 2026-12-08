
import {
    resolveConfig,
    shouldEnhanceAnchor,
    processHTMX,
} from "../utils/config.js";



export class SpiceNav extends HTMLElement {
    constructor() {
        super();

        this._connected = false;
    }

    connectedCallback() {
        if (this._connected) return;

        this._connected = true;

        this.process();
    }

    disconnectedCallback() {
        this._connected = false;
    }

    /**
     * Enhance eligible descendant navigation links.
     *
     * Can also be called explicitly after dynamic content
     * has been inserted into this navigation container.
     */
    process() {
        if (!this.isConnected) return 0;

        let processed = 0;

        this.querySelectorAll("a[href]").forEach(anchor => {
            // Do not enhance links already processed by the router
            // or another Spice navigation element.
            if (
                anchor.dataset.spiceRouterProcessed === "true"
            ) {
                return;
            }

            if (!shouldEnhanceAnchor(anchor)) {
                return;
            }

            const to = anchor.getAttribute("href");
            const config = resolveConfig(anchor);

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

            anchor.dataset.spiceNavigation = "true";
            anchor.dataset.spiceLink = "true";
            anchor.dataset.spiceRouterProcessed = "true";

            processHTMX(anchor);

            processed++;
        });

        return processed;
    }
}
