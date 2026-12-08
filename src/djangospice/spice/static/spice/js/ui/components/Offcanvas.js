
import { bodyScrollLock } from "./BodyScrollLock.js";

const OFFCANVAS_SELECTOR = "[data-offcanvas]";
const TOGGLE_SELECTOR = '[data-toggle="offcanvas"]';
const DISMISS_SELECTOR = '[data-dismiss="offcanvas"]';
const BACKDROP_SELECTOR = "[data-offcanvas-backdrop]";

const TRANSFORMS = {
    left: "translateX(-100%)",
    right: "translateX(100%)",
    top: "translateY(-100%)",
    bottom: "translateY(100%)",
};

export class Offcanvas {
    constructor(options = {}) {
        this.options = {
            animationDuration: 300,
            closeOnEscape: true,
            closeOnBackdrop: true,
            ...options,
        };

        this.app = null;
        this.initialized = false;
        this.destroyed = false;

        this.activeOffcanvas = null;
        this.triggers = new WeakMap();

        this.backdrops = new Map();
        this.closeTimers = new Map();
        this.animationFrames = new Map();

        this.handleClick = this.handleClick.bind(this);
        this.handleKeydown = this.handleKeydown.bind(this);
        this.handleAfterSwap = this.handleAfterSwap.bind(this);
    }

    /**
     * Phase 1 lifecycle.
     */
    initialize(app) {
        if (this.initialized) {
            return this;
        }

        this.app = app ?? null;
        this.destroyed = false;

        const doc = this.getDocument();

        if (!doc) {
            return this;
        }

        doc.addEventListener("click", this.handleClick);
        doc.addEventListener("keydown", this.handleKeydown);
        doc.addEventListener("htmx:afterSwap", this.handleAfterSwap);

        this.initialized = true;

        return this;
    }

    /**
     * Initialize offcanvas elements in a root.
     */
    mount(root = this.getDocument(), app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        this.forEachOffcanvas(root, (element) => {
            this.initializeOffcanvas(element);
        });

        return this;
    }

    /**
     * Close offcanvas elements belonging to a root.
     */
    unmount(root, app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        const element = this.activeOffcanvas;

        if (element && (root === element || root.contains?.(element))) {
            this.hide(element, {
                restoreFocus: false,
                reason: "unmount",
                immediate: true,
            });
        }

        return this;
    }

    /**
     * Destroy feature and release all resources.
     */
    destroy(app = this.app) {
        if (this.destroyed) {
            return;
        }

        if (app) {
            this.app = app;
        }

        const doc = this.getDocument();

        if (this.initialized && doc) {
            doc.removeEventListener("click", this.handleClick);
            doc.removeEventListener("keydown", this.handleKeydown);
            doc.removeEventListener("htmx:afterSwap", this.handleAfterSwap);
        }

        if (this.activeOffcanvas) {
            this.hide(this.activeOffcanvas, {
                restoreFocus: false,
                reason: "destroy",
                immediate: true,
            });
        }

        for (const timer of this.closeTimers.values()) {
            clearTimeout(timer);
        }

        this.closeTimers.clear();

        for (const frame of this.animationFrames.values()) {
            this.cancelFrame(frame);
        }

        this.animationFrames.clear();

        for (const backdrop of this.backdrops.values()) {
            backdrop.remove();
        }

        this.backdrops.clear();

        this.initialized = false;
        this.destroyed = true;
        this.app = null;
    }

    /**
     * Initialize one offcanvas element.
     */
    initializeOffcanvas(element) {
        if (!this.isElement(element) || !element.matches(OFFCANVAS_SELECTOR)) {
            return;
        }

        if (!element.hasAttribute("aria-hidden")) {
            element.setAttribute("aria-hidden", "true");
        }

        if (!element.hasAttribute("tabindex")) {
            element.setAttribute("tabindex", "-1");
        }

        if (element.dataset.open === "true") {
            this.show(element, {
                reason: "initialization",
                immediate: true,
                restoreFocus: false,
            });
        } else if (this.activeOffcanvas !== element) {
            element.style.pointerEvents = "none";
            element.setAttribute("aria-hidden", "true");
            this.applyClosedTransform(element);
        }
    }

    /**
     * Delegated click handling.
     */
    handleClick(event) {
        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const toggle = target.closest(TOGGLE_SELECTOR);

        if (toggle) {
            event.preventDefault();
            this.open(toggle, event);
            return;
        }

        const dismiss = target.closest(DISMISS_SELECTOR);

        if (dismiss) {
            const panel = dismiss.closest(OFFCANVAS_SELECTOR);

            if (panel) {
                event.preventDefault();
                this.hide(panel, {
                    reason: "dismiss",
                });
            }

            return;
        }

        const backdrop = target.closest(BACKDROP_SELECTOR);

        if (backdrop && target === backdrop) {
            const panel = this.findPanelForBackdrop(backdrop);

            if (
                panel &&
                this.options.closeOnBackdrop &&
                panel.dataset.backdrop !== "static"
            ) {
                this.hide(panel, {
                    reason: "backdrop",
                });
            }
        }
    }

    /**
     * Escape handling.
     */
    handleKeydown(event) {
        const panel = this.activeOffcanvas;

        if (!panel || event.key !== "Escape") {
            return;
        }

        if (
            this.options.closeOnEscape &&
            panel.dataset.keyboard !== "false"
        ) {
            event.preventDefault();

            this.hide(panel, {
                reason: "escape",
            });
        }
    }

    /**
     * Initialize dynamically swapped content.
     */
    handleAfterSwap(event) {
        const root = event.target;

        if (!root) {
            return;
        }

        this.mount(root, this.app);

        const panel = this.findOffcanvas(root);

        if (panel?.dataset.autoOpen === "true") {
            this.show(panel, {
                reason: "htmx",
                restoreFocus: false,
            });
        }
    }

    /**
     * Open from a trigger.
     */
    open(trigger, event = null) {
        if (!this.isElement(trigger)) {
            return null;
        }

        const panel = this.resolveTarget(trigger);

        if (!panel) {
            return null;
        }

        this.triggers.set(panel, trigger);

        return this.show(panel, {
            reason: "trigger",
            event,
        });
    }

    /**
     * Show an offcanvas panel.
     */
    show(panel, options = {}) {
        if (!this.isElement(panel) || !panel.matches(OFFCANVAS_SELECTOR)) {
            return false;
        }

        if (this.activeOffcanvas === panel) {
            return false;
        }

        if (this.activeOffcanvas) {
            this.hide(this.activeOffcanvas, {
                restoreFocus: false,
                reason: "replaced",
                immediate: true,
            });
        }

        this.clearCloseTimer(panel);
        this.cancelAnimation(panel);

        const doc = panel.ownerDocument;

        this.activeOffcanvas = panel;

        panel.hidden = false;
        panel.style.pointerEvents = "";
        panel.setAttribute("aria-hidden", "false");
        panel.dataset.open = "true";

        bodyScrollLock.acquire(this, doc);

        const backdrop = this.getBackdrop(panel);

        if (backdrop) {
            backdrop.hidden = false;
            backdrop.style.pointerEvents = "";
            backdrop.classList.remove("opacity-0");
        }

        if (options.immediate) {
            this.applyOpenTransform(panel);
        } else {
            this.scheduleFrame(panel, () => {
                if (this.activeOffcanvas !== panel) {
                    return;
                }

                this.applyOpenTransform(panel);
            });
        }

        this.focusPanel(panel);

        this.publish("offcanvas:shown", {
            panel,
            reason: options.reason ?? "programmatic",
            trigger: this.triggers.get(panel) ?? null,
        });

        this.dispatchDOMEvent(panel, "spice:offcanvas:shown", {
            panel,
            reason: options.reason ?? "programmatic",
        });

        return true;
    }

    /**
     * Hide an offcanvas panel.
     */
    hide(panel = this.activeOffcanvas, options = {}) {
        if (!panel || this.activeOffcanvas !== panel) {
            return false;
        }

        this.cancelAnimation(panel);
        this.clearCloseTimer(panel);

        this.activeOffcanvas = null;

        panel.dataset.open = "false";
        panel.setAttribute("aria-hidden", "true");

        this.applyClosedTransform(panel);

        const backdrop = this.getBackdrop(panel);

        if (backdrop) {
            backdrop.classList.add("opacity-0");
            backdrop.style.pointerEvents = "none";
        }

        bodyScrollLock.release(this, panel.ownerDocument);

        const trigger = this.triggers.get(panel) ?? null;

        if (options.restoreFocus !== false && trigger?.isConnected) {
            this.focusElement(trigger);
        }

        const finish = () => {
            panel.style.pointerEvents = "none";

            if (backdrop) {
                backdrop.hidden = true;
            }

            this.closeTimers.delete(panel);
        };

        if (options.immediate) {
            finish();
        } else {
            const timer = setTimeout(
                finish,
                this.options.animationDuration
            );

            this.closeTimers.set(panel, timer);
        }

        this.publish("offcanvas:hidden", {
            panel,
            reason: options.reason ?? "programmatic",
            trigger,
        });

        this.dispatchDOMEvent(panel, "spice:offcanvas:hidden", {
            panel,
            reason: options.reason ?? "programmatic",
        });

        return true;
    }

    /**
     * Backwards-compatible close method.
     */
    close(panel = this.activeOffcanvas) {
        return this.hide(panel);
    }

    /**
     * Hide immediately without animation.
     */
    hideImmediately(panel) {
        return this.hide(panel, {
            immediate: true,
            restoreFocus: false,
        });
    }

    /**
     * Resolve target from data-target or href.
     */
    resolveTarget(trigger) {
        const selector =
            trigger.dataset.target ||
            trigger.getAttribute("href");

        if (!selector || selector === "#") {
            return null;
        }

        try {
            const panel = trigger.ownerDocument.querySelector(selector);

            return panel?.matches(OFFCANVAS_SELECTOR) ? panel : null;
        } catch {
            return null;
        }
    }

    /**
     * Get or create the panel backdrop.
     */
    getBackdrop(panel) {
        if (this.backdrops.has(panel)) {
            return this.backdrops.get(panel);
        }

        const selector = panel.dataset.backdropTarget;

        if (selector) {
            try {
                const existing = panel.ownerDocument.querySelector(selector);

                if (existing) {
                    this.backdrops.set(panel, existing);
                    return existing;
                }
            } catch {
                // Invalid selector: use a generated backdrop.
            }
        }

        const doc = panel.ownerDocument;
        const backdrop = doc.createElement("div");

        backdrop.setAttribute("data-offcanvas-backdrop", "");
        backdrop.setAttribute("aria-hidden", "true");
        backdrop.className =
            "fixed inset-0 z-40 bg-black/50 transition-opacity duration-300";

        backdrop.style.pointerEvents = "none";
        backdrop.style.opacity = "0";
        backdrop.hidden = true;

        doc.body.appendChild(backdrop);

        this.backdrops.set(panel, backdrop);

        return backdrop;
    }

    findPanelForBackdrop(backdrop) {
        for (const [panel, candidate] of this.backdrops.entries()) {
            if (candidate === backdrop) {
                return panel;
            }
        }

        return this.activeOffcanvas;
    }

    /**
     * Resolve the first offcanvas element in a root.
     */
    findOffcanvas(root) {
        if (this.isElement(root) && root.matches(OFFCANVAS_SELECTOR)) {
            return root;
        }

        return root.querySelector?.(OFFCANVAS_SELECTOR) ?? null;
    }

    forEachOffcanvas(root, callback) {
        if (this.isElement(root) && root.matches(OFFCANVAS_SELECTOR)) {
            callback(root);
        }

        root.querySelectorAll?.(OFFCANVAS_SELECTOR).forEach(callback);
    }

    /**
     * Apply the closed transform based on placement.
     */
    applyClosedTransform(panel) {
        const placement = this.getPlacement(panel);

        panel.style.transform = TRANSFORMS[placement];
    }

    /**
     * Apply the open transform.
     */
    applyOpenTransform(panel) {
        panel.style.transform = "translate(0, 0)";

        const backdrop = this.getBackdrop(panel);

        if (backdrop) {
            backdrop.style.opacity = "1";
            backdrop.style.pointerEvents = "";
        }
    }

    getPlacement(panel) {
        const placement = panel.dataset.placement || "right";

        return Object.hasOwn(TRANSFORMS, placement)
            ? placement
            : "right";
    }

    focusPanel(panel) {
        const autofocus = panel.querySelector("[autofocus]");

        this.focusElement(autofocus || panel);
    }

    focusElement(element) {
        if (!element?.isConnected || typeof element.focus !== "function") {
            return;
        }

        try {
            element.focus({ preventScroll: true });
        } catch {
            element.focus();
        }
    }

    scheduleFrame(panel, callback) {
        this.cancelAnimation(panel);

        const win = panel.ownerDocument.defaultView;

        if (!win?.requestAnimationFrame) {
            callback();
            return;
        }

        const id = win.requestAnimationFrame(() => {
            this.animationFrames.delete(panel);
            callback();
        });

        this.animationFrames.set(panel, {
            type: "raf",
            id,
            window: win,
        });
    }

    cancelAnimation(panel) {
        const frame = this.animationFrames.get(panel);

        if (!frame) {
            return;
        }

        this.cancelFrame(frame);
        this.animationFrames.delete(panel);
    }

    cancelFrame(frame) {
        if (frame.type === "raf") {
            frame.window?.cancelAnimationFrame?.(frame.id);
        } else {
            clearTimeout(frame.id);
        }
    }

    clearCloseTimer(panel) {
        const timer = this.closeTimers.get(panel);

        if (timer !== undefined) {
            clearTimeout(timer);
            this.closeTimers.delete(panel);
        }
    }

    getEventElement(event) {
        const target = event.target;

        if (this.isElement(target)) {
            return target;
        }

        return target?.parentElement ?? null;
    }

    isElement(value) {
        return Boolean(value && value.nodeType === 1);
    }

    getDocument() {
        return typeof document !== "undefined" ? document : null;
    }

    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }

    dispatchDOMEvent(element, eventName, detail) {
        const EventConstructor =
            element.ownerDocument?.defaultView?.CustomEvent;

        if (!EventConstructor) {
            return;
        }

        element.dispatchEvent(
            new EventConstructor(eventName, {
                bubbles: true,
                detail,
            })
        );
    }
}
