
import {
    resolveConfig,
    shouldEnhanceAnchor,
    processHTMX,
} from "../utils/config.js";



export class SpiceBoost extends HTMLElement {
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
     * Enhance eligible descendant anchors.
     *
     * Safe to call repeatedly. Already processed anchors are
     * ignored using the original router marker.
     */
    process() {
        if (!this.isConnected) return 0;

        let processed = 0;

        this.querySelectorAll("a[href]").forEach(anchor => {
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
            anchor.dataset.spiceRouterProcessed = "true";

            processHTMX(anchor);

            processed++;
        });

        return processed;
    }
}
