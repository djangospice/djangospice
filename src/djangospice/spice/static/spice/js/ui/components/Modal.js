
import { bodyScrollLock } from "./BodyScrollLock.js";

const MODAL_SELECTOR = "[data-modal]";
const MODAL_TOGGLE_SELECTOR = '[data-toggle="modal"]';
const MODAL_DISMISS_SELECTOR = '[data-dismiss="modal"]';

const FOCUSABLE_SELECTOR = [
    "a[href]",
    "area[href]",
    "input:not([disabled]):not([type='hidden'])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "button:not([disabled])",
    "iframe",
    "object",
    "embed",
    "[contenteditable='true']",
    "[tabindex]:not([tabindex='-1'])",
].join(",");

export class Modal {
    constructor(options = {}) {
        this.options = {
            closeOnBackdrop: true,
            closeOnEscape: true,
            ...options,
        };

        this.app = null;
        this.initialized = false;
        this.destroyed = false;

        this.activeModals = [];
        this.modalTriggers = new WeakMap();
        this.focusFrames = new Map();

        this.handleClick = this.handleClick.bind(this);
        this.handleKeydown = this.handleKeydown.bind(this);
        this.handleAfterSwap = this.handleAfterSwap.bind(this);
    }

    /**
     * Phase 1 lifecycle: initialize the feature.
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

        // HTMX is optional. Delegated document listeners also support
        // content inserted by other mechanisms.
        doc.addEventListener("htmx:afterSwap", this.handleAfterSwap);

        this.initialized = true;

        return this;
    }

    /**
     * Phase 1 lifecycle: initialize modal elements in a root.
     *
     * Includes the root itself when it is a modal.
     */
    mount(root = this.getDocument(), app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        this.forEachModal(root, (modal) => {
            this.initializeModal(modal);
        });

        return this;
    }

    /**
     * Phase 1 lifecycle: release resources belonging to a root.
     */
    unmount(root, app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        const affected = this.activeModals.filter((modal) => {
            return root === modal || root.contains?.(modal);
        });

        for (const modal of affected) {
            this.hide(modal, {
                restoreFocus: false,
                reason: "unmount",
            });
        }

        return this;
    }

    /**
     * Phase 1 lifecycle: destroy the feature.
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

        for (const frame of this.focusFrames.values()) {
            this.cancelFrame(frame);
        }

        this.focusFrames.clear();

        for (const modal of [...this.activeModals]) {
            this.hide(modal, {
                restoreFocus: false,
                reason: "destroy",
            });
        }

        this.activeModals = [];
        this.initialized = false;
        this.destroyed = true;
        this.app = null;
    }

    /**
     * Initialize one modal element.
     */
    initializeModal(modal) {
        if (!this.isElement(modal) || !modal.matches(MODAL_SELECTOR)) {
            return;
        }

        if (!modal.hasAttribute("aria-hidden")) {
            modal.setAttribute("aria-hidden", "true");
        }

        if (!modal.hasAttribute("role")) {
            modal.setAttribute("role", "dialog");
        }

        if (!modal.hasAttribute("aria-modal")) {
            modal.setAttribute("aria-modal", "true");
        }

        if (!modal.hasAttribute("tabindex")) {
            modal.setAttribute("tabindex", "-1");
        }

        if (modal.dataset.open === "true") {
            this.show(modal, {
                reason: "initialization",
                restoreFocus: false,
            });
        } else if (!this.activeModals.includes(modal)) {
            modal.hidden = true;
            modal.setAttribute("aria-hidden", "true");
        }
    }

    /**
     * Handle delegated clicks.
     */
    handleClick(event) {
        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const toggle = target.closest(MODAL_TOGGLE_SELECTOR);

        if (toggle) {
            event.preventDefault();
            this.open(toggle, event);
            return;
        }

        const dismiss = target.closest(MODAL_DISMISS_SELECTOR);

        if (dismiss) {
            const modal = dismiss.closest(MODAL_SELECTOR);

            if (modal) {
                event.preventDefault();
                this.hide(modal, {
                    reason: "dismiss",
                });
            }

            return;
        }

        const backdropModal = target.closest(MODAL_SELECTOR);

        if (
            backdropModal &&
            target === backdropModal &&
            this.options.closeOnBackdrop &&
            backdropModal.dataset.backdrop !== "static"
        ) {
            this.hide(backdropModal, {
                reason: "backdrop",
            });
        }
    }

    /**
     * Handle keyboard navigation.
     */
    handleKeydown(event) {
        const modal = this.getTopModal();

        if (!modal) {
            return;
        }

        if (event.key === "Escape") {
            const keyboardEnabled =
                modal.dataset.keyboard !== "false" &&
                this.options.closeOnEscape;

            if (keyboardEnabled) {
                event.preventDefault();
                this.hide(modal, {
                    reason: "escape",
                });
            }

            return;
        }

        if (event.key === "Tab") {
            this.trapFocus(event, modal);
        }
    }

    /**
     * Initialize modals after an HTMX swap.
     */
    handleAfterSwap(event) {
        const root = event.target;

        if (!root) {
            return;
        }

        this.mount(root, this.app);

        const modal = this.findModal(root);

        if (modal?.dataset.autoOpen === "true") {
            this.show(modal, {
                reason: "htmx",
                restoreFocus: false,
            });
        }
    }

    /**
     * Open a modal from a trigger element.
     */
    open(trigger, event = null) {
        if (!this.isElement(trigger)) {
            return null;
        }

        const modal = this.resolveTarget(trigger);

        if (!modal) {
            return null;
        }

        this.modalTriggers.set(modal, trigger);

        return this.show(modal, {
            reason: "trigger",
            event,
        });
    }

    /**
     * Show a modal.
     */
    show(modal, options = {}) {
        if (!this.isElement(modal) || !modal.matches(MODAL_SELECTOR)) {
            return false;
        }

        if (this.activeModals.includes(modal)) {
            return false;
        }

        this.initializeModalAttributes(modal);

        const doc = modal.ownerDocument;

        modal.hidden = false;
        modal.setAttribute("aria-hidden", "false");
        modal.setAttribute("aria-modal", "true");

        modal.dataset.open = "true";

        this.activeModals.push(modal);
        bodyScrollLock.acquire(this, doc);

        this.scheduleInitialFocus(modal);

        this.publish("modal:shown", {
            modal,
            reason: options.reason ?? "programmatic",
            trigger: this.modalTriggers.get(modal) ?? null,
        });

        this.dispatchDOMEvent(modal, "spice:modal:shown", {
            modal,
            reason: options.reason ?? "programmatic",
        });

        return true;
    }

    /**
     * Hide a modal.
     */
    hide(modal, options = {}) {
        if (!this.isElement(modal)) {
            return false;
        }

        const index = this.activeModals.indexOf(modal);

        if (index === -1) {
            return false;
        }

        this.activeModals.splice(index, 1);

        const frame = this.focusFrames.get(modal);

        if (frame !== undefined) {
            this.cancelFrame(frame);
            this.focusFrames.delete(modal);
        }

        modal.hidden = true;
        modal.setAttribute("aria-hidden", "true");
        modal.dataset.open = "false";

        bodyScrollLock.release(this, modal.ownerDocument);

        const trigger = this.modalTriggers.get(modal) ?? null;

        if (options.restoreFocus !== false && trigger?.isConnected) {
            this.focusElement(trigger);
        }

        this.publish("modal:hidden", {
            modal,
            reason: options.reason ?? "programmatic",
            trigger,
        });

        this.dispatchDOMEvent(modal, "spice:modal:hidden", {
            modal,
            reason: options.reason ?? "programmatic",
        });

        // When another modal remains open, keep focus inside the top one.
        const topModal = this.getTopModal();

        if (topModal && options.restoreFocus !== false) {
            this.focusElement(this.getPreferredFocusElement(topModal));
        }

        return true;
    }

    /**
     * Backwards-compatible close method.
     */
    close(modal) {
        return this.hide(modal);
    }

    /**
     * Close the topmost active modal.
     */
    closeTopModal() {
        const modal = this.getTopModal();

        if (modal) {
            return this.hide(modal, {
                reason: "programmatic",
            });
        }

        return false;
    }

    /**
     * Return the topmost modal.
     */
    getTopModal() {
        return this.activeModals.at(-1) ?? null;
    }

    /**
     * Keep keyboard focus inside the topmost modal.
     */
    trapFocus(event, modal) {
        const focusable = this.getFocusableElements(modal);

        if (focusable.length === 0) {
            event.preventDefault();
            this.focusElement(modal);
            return;
        }

        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        const active = modal.ownerDocument.activeElement;

        if (event.shiftKey) {
            if (active === first || !modal.contains(active)) {
                event.preventDefault();
                this.focusElement(last);
            }
        } else if (active === last || !modal.contains(active)) {
            event.preventDefault();
            this.focusElement(first);
        }
    }

    /**
     * Find visible, enabled focusable descendants.
     */
    getFocusableElements(modal) {
        return [...modal.querySelectorAll(FOCUSABLE_SELECTOR)].filter((element) => {
            return (
                !element.disabled &&
                element.getAttribute("aria-hidden") !== "true" &&
                element.getClientRects().length > 0
            );
        });
    }

    /**
     * Schedule focus after the modal has been displayed.
     */
    scheduleInitialFocus(modal) {
        const previousFrame = this.focusFrames.get(modal);

        if (previousFrame !== undefined) {
            this.cancelFrame(previousFrame);
        }

        const frame = this.requestFrame(() => {
            this.focusFrames.delete(modal);

            if (!this.activeModals.includes(modal)) {
                return;
            }

            this.focusElement(this.getPreferredFocusElement(modal));
        });

        this.focusFrames.set(modal, frame);
    }

    getPreferredFocusElement(modal) {
        return (
            modal.querySelector("[autofocus]") ||
            this.getFocusableElements(modal)[0] ||
            modal
        );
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

    /**
     * Resolve a modal target from data-target or href.
     */
    resolveTarget(trigger) {
        const selector =
            trigger.dataset.target ||
            trigger.getAttribute("href");

        if (!selector || selector === "#") {
            return null;
        }

        try {
            const modal = trigger.ownerDocument.querySelector(selector);

            return modal?.matches(MODAL_SELECTOR) ? modal : null;
        } catch {
            return null;
        }
    }

    /**
     * Find the first modal in a root, including the root itself.
     */
    findModal(root) {
        if (this.isElement(root) && root.matches(MODAL_SELECTOR)) {
            return root;
        }

        return root.querySelector?.(MODAL_SELECTOR) ?? null;
    }

    forEachModal(root, callback) {
        if (this.isElement(root) && root.matches(MODAL_SELECTOR)) {
            callback(root);
        }

        root.querySelectorAll?.(MODAL_SELECTOR).forEach(callback);
    }

    initializeModalAttributes(modal) {
        if (!modal.hasAttribute("role")) {
            modal.setAttribute("role", "dialog");
        }

        if (!modal.hasAttribute("tabindex")) {
            modal.setAttribute("tabindex", "-1");
        }

        modal.setAttribute("aria-modal", "true");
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
        if (typeof document === "undefined") {
            return null;
        }

        return document;
    }

    requestFrame(callback) {
        const win = this.getDocument()?.defaultView;

        if (win?.requestAnimationFrame) {
            return {
                type: "raf",
                id: win.requestAnimationFrame(callback),
            };
        }

        return {
            type: "timeout",
            id: setTimeout(callback, 0),
        };
    }

    cancelFrame(frame) {
        if (!frame) {
            return;
        }

        const win = this.getDocument()?.defaultView;

        if (frame.type === "raf") {
            win?.cancelAnimationFrame?.(frame.id);
        } else {
            clearTimeout(frame.id);
        }
    }

    /**
     * Publish through the Phase 1 EventBus.
     */
    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }

    /**
     * Preserve the existing DOM custom event API.
     */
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
