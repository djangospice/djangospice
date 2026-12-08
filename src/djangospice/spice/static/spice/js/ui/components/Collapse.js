
const COLLAPSE_SELECTOR = "[data-collapse-content]";
const TOGGLE_SELECTOR = '[data-toggle="collapse"]';

export class Collapse {
    constructor(options = {}) {
        this.options = {
            closeOthers: false,
            ...options,
        };

        this.app = null;
        this.initialized = false;
        this.destroyed = false;

        this.openElements = new Set();
        this.triggers = new WeakMap();

        this.handleClick = this.handleClick.bind(this);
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
        doc.addEventListener("htmx:afterSwap", this.handleAfterSwap);

        this.initialized = true;

        return this;
    }

    /**
     * Initialize collapse elements in a DOM root.
     */
    mount(root = this.getDocument(), app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        this.forEachCollapse(root, (element) => {
            this.initializeCollapse(element);
        });

        return this;
    }

    /**
     * Release collapse resources belonging to a root.
     */
    unmount(root, app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        for (const element of [...this.openElements]) {
            if (root === element || root.contains?.(element)) {
                this.openElements.delete(element);
            }
        }

        return this;
    }

    /**
     * Destroy feature resources.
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
            doc.removeEventListener("htmx:afterSwap", this.handleAfterSwap);
        }

        this.openElements.clear();

        this.initialized = false;
        this.destroyed = true;
        this.app = null;
    }

    /**
     * Initialize an individual collapse element.
     */
    initializeCollapse(element) {
        if (
            !this.isElement(element) ||
            !element.matches(COLLAPSE_SELECTOR)
        ) {
            return;
        }

        const open = element.dataset.open === "true";

        element.hidden = !open;
        element.setAttribute("aria-hidden", String(!open));

        if (open) {
            this.openElements.add(element);
        } else {
            this.openElements.delete(element);
        }

        this.syncTrigger(element, open);
    }

    /**
     * Handle delegated click interactions.
     */
    handleClick(event) {
        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const trigger = target.closest(TOGGLE_SELECTOR);

        if (!trigger) {
            return;
        }

        event.preventDefault();

        this.toggleFromTrigger(trigger, event);
    }

    /**
     * Initialize dynamically swapped content.
     */
    handleAfterSwap(event) {
        if (event.target) {
            this.mount(event.target, this.app);
        }
    }

    /**
     * Toggle from a trigger element.
     */
    toggleFromTrigger(trigger, event = null) {
        const element = this.resolveTarget(trigger);

        if (!element) {
            return false;
        }

        this.triggers.set(element, trigger);

        return this.toggle(element, {
            reason: "trigger",
            trigger,
            event,
        });
    }

    /**
     * Toggle a collapse element.
     */
    toggle(element, options = {}) {
        if (!this.isCollapse(element)) {
            return false;
        }

        if (this.openElements.has(element)) {
            return this.hide(element, options);
        }

        return this.show(element, options);
    }

    /**
     * Expand a collapse element.
     */
    show(element, options = {}) {
        if (!this.isCollapse(element)) {
            return false;
        }

        if (this.openElements.has(element)) {
            return false;
        }

        if (this.shouldCloseOthers(element)) {
            this.closeAccordionSiblings(element);
        }

        const trigger = options.trigger || this.findTrigger(element);

        if (trigger) {
            this.triggers.set(element, trigger);
        }

        element.hidden = false;
        element.dataset.open = "true";
        element.setAttribute("aria-hidden", "false");

        this.openElements.add(element);

        this.syncTrigger(element, true);

        const detail = {
            element,
            trigger,
            reason: options.reason ?? "programmatic",
        };

        this.publish("collapse:shown", detail);

        this.dispatchDOMEvent(
            element,
            "spice:collapse:shown",
            detail
        );

        return true;
    }

    /**
     * Collapse an element.
     */
    hide(element, options = {}) {
        if (!this.isCollapse(element) || !this.openElements.has(element)) {
            return false;
        }

        this.openElements.delete(element);

        element.hidden = true;
        element.dataset.open = "false";
        element.setAttribute("aria-hidden", "true");

        this.syncTrigger(element, false);

        const trigger = this.triggers.get(element) || this.findTrigger(element);

        const detail = {
            element,
            trigger,
            reason: options.reason ?? "programmatic",
        };

        this.publish("collapse:hidden", detail);

        this.dispatchDOMEvent(
            element,
            "spice:collapse:hidden",
            detail
        );

        return true;
    }

    /**
     * Find and close accordion siblings.
     */
    closeAccordionSiblings(element) {
        const accordion = element.closest("[data-accordion]");

        if (!accordion) {
            return;
        }

        const siblings = accordion.querySelectorAll(COLLAPSE_SELECTOR);

        siblings.forEach((sibling) => {
            if (
                sibling !== element &&
                this.openElements.has(sibling)
            ) {
                this.hide(sibling, {
                    reason: "accordion",
                });
            }
        });
    }

    /**
     * Determine whether other elements should close.
     */
    shouldCloseOthers(element) {
        const accordion = element.closest("[data-accordion]");

        if (accordion) {
            return accordion.dataset.allowMultiple !== "true";
        }

        return this.options.closeOthers;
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
            return trigger.ownerDocument.querySelector(selector);
        } catch {
            return null;
        }
    }

    /**
     * Find trigger associated with a collapse element.
     */
    findTrigger(element) {
        const explicitSelector = element.dataset.toggleTarget;

        if (explicitSelector) {
            try {
                return element.ownerDocument.querySelector(explicitSelector);
            } catch {
                return null;
            }
        }

        const parent = element.parentElement;

        return parent?.querySelector(
            `${TOGGLE_SELECTOR}[data-target="#${this.escapeId(element.id)}"]`
        ) ?? null;
    }

    /**
     * Synchronize trigger accessibility attributes.
     */
    syncTrigger(element, expanded) {
        const trigger = this.triggers.get(element) || this.findTrigger(element);

        if (!trigger) {
            return;
        }

        trigger.setAttribute("aria-expanded", String(expanded));

        if (element.id && !trigger.hasAttribute("aria-controls")) {
            trigger.setAttribute("aria-controls", element.id);
        }

        const icon = trigger.querySelector("[data-collapse-chevron]");

        if (icon) {
            icon.classList.toggle("rotate-180", expanded);
        }
    }

    /**
     * Initialize all collapse elements in a root.
     */
    forEachCollapse(root, callback) {
        if (
            this.isElement(root) &&
            root.matches(COLLAPSE_SELECTOR)
        ) {
            callback(root);
        }

        root.querySelectorAll?.(COLLAPSE_SELECTOR).forEach(callback);
    }

    isCollapse(element) {
        return (
            this.isElement(element) &&
            element.matches(COLLAPSE_SELECTOR)
        );
    }

    isElement(value) {
        return Boolean(value && value.nodeType === 1);
    }

    getEventElement(event) {
        const target = event.target;

        if (this.isElement(target)) {
            return target;
        }

        return target?.parentElement ?? null;
    }

    getDocument() {
        return typeof document !== "undefined" ? document : null;
    }

    escapeId(id) {
        if (typeof CSS !== "undefined" && CSS.escape) {
            return CSS.escape(id);
        }

        return id.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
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
