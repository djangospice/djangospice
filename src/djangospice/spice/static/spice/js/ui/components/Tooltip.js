
const TOOLTIP_TRIGGER_SELECTOR = "[data-tooltip]";
const POPOVER_TRIGGER_SELECTOR = '[data-toggle="popover"]';

const TOOLTIP_ID = "spice-global-tooltip";

export class Tooltip {
    constructor(options = {}) {
        this.options = {
            tooltipOffset: 8,
            popoverOffset: 8,
            ...options,
        };

        this.app = null;
        this.initialized = false;
        this.destroyed = false;

        this.activeTooltip = null;
        this.activePopover = null;

        this.tooltipElement = null;
        this.resizeFrame = null;

        this.handleMouseOver = this.handleMouseOver.bind(this);
        this.handleMouseOut = this.handleMouseOut.bind(this);
        this.handleFocusIn = this.handleFocusIn.bind(this);
        this.handleFocusOut = this.handleFocusOut.bind(this);
        this.handleClick = this.handleClick.bind(this);
        this.handleKeyDown = this.handleKeyDown.bind(this);
        this.handleResize = this.handleResize.bind(this);
        this.handleScroll = this.handleScroll.bind(this);
        this.handleAfterSwap = this.handleAfterSwap.bind(this);
    }

    initialize(app) {
        if (this.initialized) {
            return this;
        }

        this.app = app ?? null;
        this.destroyed = false;

        const doc = this.getDocument();
        const win = doc?.defaultView;

        if (!doc || !win) {
            return this;
        }

        doc.addEventListener("mouseover", this.handleMouseOver);
        doc.addEventListener("mouseout", this.handleMouseOut);
        doc.addEventListener("focusin", this.handleFocusIn);
        doc.addEventListener("focusout", this.handleFocusOut);
        doc.addEventListener("click", this.handleClick);
        doc.addEventListener("keydown", this.handleKeyDown);
        doc.addEventListener("htmx:afterSwap", this.handleAfterSwap);

        win.addEventListener("resize", this.handleResize);
        win.addEventListener("scroll", this.handleScroll, true);

        this.initialized = true;

        return this;
    }

    mount(root = this.getDocument(), app = this.app) {
        if (app) {
            this.app = app;
        }

        if (!root) {
            return this;
        }

        this.forEachTrigger(root, (trigger) => {
            this.initializeTrigger(trigger);
        });

        return this;
    }

    unmount(root, app = this.app) {
        if (app) {
            this.app = app;
        }

        if (!root) {
            return this;
        }

        if (
            this.activeTooltip &&
            this.contains(root, this.activeTooltip.trigger)
        ) {
            this.hideTooltip("unmount");
        }

        if (
            this.activePopover &&
            this.contains(root, this.activePopover.trigger)
        ) {
            this.hidePopover("unmount");
        }

        return this;
    }

    destroy(app = this.app) {
        if (this.destroyed) {
            return;
        }

        if (app) {
            this.app = app;
        }

        const doc = this.getDocument();
        const win = doc?.defaultView;

        if (this.initialized && doc) {
            doc.removeEventListener("mouseover", this.handleMouseOver);
            doc.removeEventListener("mouseout", this.handleMouseOut);
            doc.removeEventListener("focusin", this.handleFocusIn);
            doc.removeEventListener("focusout", this.handleFocusOut);
            doc.removeEventListener("click", this.handleClick);
            doc.removeEventListener("keydown", this.handleKeyDown);
            doc.removeEventListener("htmx:afterSwap", this.handleAfterSwap);
        }

        if (this.initialized && win) {
            win.removeEventListener("resize", this.handleResize);
            win.removeEventListener("scroll", this.handleScroll, true);
        }

        this.cancelReposition();

        this.hideTooltip("destroy");
        this.hidePopover("destroy");

        this.tooltipElement?.remove();
        this.tooltipElement = null;

        this.initialized = false;
        this.destroyed = true;
        this.app = null;
    }

    initializeTrigger(trigger) {
        if (!this.isElement(trigger)) {
            return;
        }

        if (trigger.matches(TOOLTIP_TRIGGER_SELECTOR)) {
            if (!trigger.hasAttribute("aria-describedby")) {
                trigger.dataset.spiceTooltipManaged = "true";
            }
        }

        if (trigger.matches(POPOVER_TRIGGER_SELECTOR)) {
            if (!trigger.hasAttribute("aria-haspopup")) {
                trigger.setAttribute("aria-haspopup", "dialog");
                trigger.dataset.spicePopoverManaged = "true";
            }

            if (!trigger.hasAttribute("aria-expanded")) {
                trigger.setAttribute("aria-expanded", "false");
            }
        }
    }

    forEachTrigger(root, callback) {
        if (!root) {
            return;
        }

        if (
            this.isElement(root) &&
            root.matches(
                `${TOOLTIP_TRIGGER_SELECTOR}, ${POPOVER_TRIGGER_SELECTOR}`
            )
        ) {
            callback(root);
        }

        root.querySelectorAll?.(
            `${TOOLTIP_TRIGGER_SELECTOR}, ${POPOVER_TRIGGER_SELECTOR}`
        ).forEach(callback);
    }

    handleAfterSwap(event) {
        if (event.target) {
            this.mount(event.target, this.app);
        }
    }

    // ---------------------------------------------------------------------
    // Tooltips
    // ---------------------------------------------------------------------

    handleMouseOver(event) {
        const trigger = this.closest(event.target, TOOLTIP_TRIGGER_SELECTOR);

        if (!trigger || this.activeTooltip?.trigger === trigger) {
            return;
        }

        if (event.relatedTarget && trigger.contains(event.relatedTarget)) {
            return;
        }

        this.showTooltip(trigger);
    }

    handleMouseOut(event) {
        const trigger = this.closest(event.target, TOOLTIP_TRIGGER_SELECTOR);

        if (!trigger || this.activeTooltip?.trigger !== trigger) {
            return;
        }

        if (event.relatedTarget && trigger.contains(event.relatedTarget)) {
            return;
        }

        if (
            this.activeTooltip?.focused &&
            trigger.matches(":focus")
        ) {
            return;
        }

        this.hideTooltip("pointer");
    }

    handleFocusIn(event) {
        const trigger = this.closest(event.target, TOOLTIP_TRIGGER_SELECTOR);

        if (trigger) {
            this.showTooltip(trigger, { focused: true });
        }
    }

    handleFocusOut(event) {
        const trigger = this.closest(event.target, TOOLTIP_TRIGGER_SELECTOR);

        if (!trigger || this.activeTooltip?.trigger !== trigger) {
            return;
        }

        if (event.relatedTarget && trigger.contains(event.relatedTarget)) {
            return;
        }

        if (this.activeTooltip.pointerInside) {
            return;
        }

        this.hideTooltip("focus");
    }

    showTooltip(trigger, options = {}) {
        if (!this.isElement(trigger) || !trigger.isConnected) {
            return;
        }

        const content = trigger.dataset.tooltip;

        if (!content) {
            return;
        }

        if (this.activeTooltip?.trigger === trigger) {
            this.activeTooltip.focused ||= Boolean(options.focused);
            return;
        }

        this.hideTooltip("replaced");

        const tooltip = this.getTooltipElement();

        tooltip.textContent = content;
        tooltip.hidden = false;

        const previousDescribedBy = trigger.getAttribute("aria-describedby");

        this.activeTooltip = {
            trigger,
            element: tooltip,
            focused: Boolean(options.focused),
            pointerInside: false,
            previousDescribedBy,
        };

        trigger.setAttribute("aria-describedby", TOOLTIP_ID);

        this.position(
            trigger,
            tooltip,
            trigger.dataset.tooltipPlacement || "top",
            this.options.tooltipOffset
        );

        this.publish("tooltip:shown", { trigger, element: tooltip });
    }

    hideTooltip(reason = "programmatic") {
        const active = this.activeTooltip;

        if (!active) {
            return false;
        }

        this.activeTooltip = null;

        const { trigger, element, previousDescribedBy } = active;

        if (trigger?.isConnected) {
            if (previousDescribedBy) {
                trigger.setAttribute("aria-describedby", previousDescribedBy);
            } else {
                trigger.removeAttribute("aria-describedby");
            }
        }

        if (element) {
            element.hidden = true;
            element.textContent = "";
        }

        this.publish("tooltip:hidden", { trigger, reason });

        return true;
    }

    getTooltipElement() {
        if (this.tooltipElement?.isConnected) {
            return this.tooltipElement;
        }

        const doc = this.getDocument();

        if (!doc) {
            return null;
        }

        let tooltip = doc.getElementById(TOOLTIP_ID);

        if (!tooltip) {
            tooltip = doc.createElement("div");
            tooltip.id = TOOLTIP_ID;
            tooltip.className =
                "fixed z-[9999] rounded-md bg-gray-900 px-3 py-2 text-xs text-white shadow-lg pointer-events-none";
            tooltip.setAttribute("role", "tooltip");
            tooltip.hidden = true;

            doc.body.appendChild(tooltip);
        }

        this.tooltipElement = tooltip;

        return tooltip;
    }

    // ---------------------------------------------------------------------
    // Popovers
    // ---------------------------------------------------------------------

    handleClick(event) {
        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const trigger = target.closest(POPOVER_TRIGGER_SELECTOR);

        if (trigger) {
            event.preventDefault();
            this.togglePopover(trigger);
            return;
        }

        if (!this.activePopover) {
            return;
        }

        const { trigger: activeTrigger, element } = this.activePopover;

        if (
            activeTrigger.contains(target) ||
            element.contains(target)
        ) {
            return;
        }

        this.hidePopover("outside");
    }

    togglePopover(trigger) {
        if (this.activePopover?.trigger === trigger) {
            this.hidePopover("toggle");
            return false;
        }

        this.hidePopover("replaced");

        return this.showPopover(trigger);
    }

    showPopover(trigger) {
        if (!this.isElement(trigger) || !trigger.isConnected) {
            return false;
        }

        const doc = trigger.ownerDocument;
        const popover = this.createPopover(trigger);

        if (!popover) {
            return false;
        }

        doc.body.appendChild(popover);

        const previousExpanded = trigger.getAttribute("aria-expanded");

        trigger.setAttribute("aria-expanded", "true");

        if (!trigger.hasAttribute("aria-controls")) {
            trigger.setAttribute("aria-controls", popover.id);
        }

        this.activePopover = {
            trigger,
            element: popover,
            previousExpanded,
            previousControls: trigger.getAttribute("aria-controls"),
        };

        this.position(
            trigger,
            popover,
            trigger.dataset.popoverPlacement || "bottom",
            this.options.popoverOffset
        );

        this.publish("popover:shown", {
            trigger,
            element: popover,
        });

        return true;
    }

    createPopover(trigger) {
        const doc = trigger.ownerDocument;
        const popover = doc.createElement("div");

        popover.id = this.createId("spice-popover");
        popover.className =
            "fixed z-[9998] min-w-[220px] max-w-[360px] rounded-lg border border-gray-200 bg-white p-4 shadow-xl";
        popover.setAttribute("role", "dialog");
        popover.setAttribute("aria-modal", "false");
        popover.hidden = false;

        const templateSelector = trigger.dataset.popoverTemplate;

        if (templateSelector) {
            let template;

            try {
                template = doc.querySelector(templateSelector);
            } catch {
                return null;
            }

            if (!template) {
                return null;
            }

            if (template instanceof HTMLTemplateElement) {
                popover.appendChild(template.content.cloneNode(true));
            } else {
                popover.appendChild(template.cloneNode(true));
            }
        } else {
            const title = trigger.dataset.popoverTitle;
            const content =
                trigger.dataset.popoverContent ||
                trigger.dataset.popover;

            if (title) {
                const heading = doc.createElement("h3");
                heading.className = "mb-2 font-semibold text-gray-900";
                heading.textContent = title;
                popover.appendChild(heading);
            }

            if (content) {
                const body = doc.createElement("div");
                body.className = "text-sm text-gray-700";
                body.textContent = content;
                popover.appendChild(body);
            }
        }

        return popover;
    }

    hidePopover(reason = "programmatic") {
        const active = this.activePopover;

        if (!active) {
            return false;
        }

        this.activePopover = null;

        const {
            trigger,
            element,
            previousExpanded,
            previousControls,
        } = active;

        if (trigger?.isConnected) {
            trigger.setAttribute(
                "aria-expanded",
                previousExpanded ?? "false"
            );

            if (previousControls) {
                trigger.setAttribute("aria-controls", previousControls);
            } else {
                trigger.removeAttribute("aria-controls");
            }
        }

        element?.remove();

        this.publish("popover:hidden", {
            trigger,
            element,
            reason,
        });

        return true;
    }

    // ---------------------------------------------------------------------
    // Positioning
    // ---------------------------------------------------------------------

    position(trigger, element, placement = "bottom", offset = 8) {
        if (!trigger?.isConnected || !element?.isConnected) {
            return;
        }

        const triggerRect = trigger.getBoundingClientRect();
        const elementRect = element.getBoundingClientRect();

        const win = trigger.ownerDocument.defaultView;

        if (!win) {
            return;
        }

        const viewportWidth = win.innerWidth;
        const viewportHeight = win.innerHeight;

        const candidates = {
            top: {
                x: triggerRect.left + (triggerRect.width - elementRect.width) / 2,
                y: triggerRect.top - elementRect.height - offset,
            },
            bottom: {
                x: triggerRect.left + (triggerRect.width - elementRect.width) / 2,
                y: triggerRect.bottom + offset,
            },
            left: {
                x: triggerRect.left - elementRect.width - offset,
                y: triggerRect.top + (triggerRect.height - elementRect.height) / 2,
            },
            right: {
                x: triggerRect.right + offset,
                y: triggerRect.top + (triggerRect.height - elementRect.height) / 2,
            },
        };

        const fallbacks = {
            top: "bottom",
            bottom: "top",
            left: "right",
            right: "left",
        };

        let selected = candidates[placement] ? placement : "bottom";
        let coordinates = candidates[selected];

        const fits = (position) =>
            position.x >= 0 &&
            position.y >= 0 &&
            position.x + elementRect.width <= viewportWidth &&
            position.y + elementRect.height <= viewportHeight;

        if (!fits(coordinates) && fits(candidates[fallbacks[selected]])) {
            selected = fallbacks[selected];
            coordinates = candidates[selected];
        }

        const maxX = Math.max(0, viewportWidth - elementRect.width - 8);
        const maxY = Math.max(0, viewportHeight - elementRect.height - 8);

        element.style.position = "fixed";
        element.style.left = `${Math.min(Math.max(8, coordinates.x), maxX)}px`;
        element.style.top = `${Math.min(Math.max(8, coordinates.y), maxY)}px`;
    }

    scheduleReposition() {
        if (!this.activeTooltip && !this.activePopover) {
            return;
        }

        if (this.resizeFrame !== null) {
            return;
        }

        const win = this.getDocument()?.defaultView;

        if (!win?.requestAnimationFrame) {
            return;
        }

        this.resizeFrame = win.requestAnimationFrame(() => {
            this.resizeFrame = null;

            if (this.activeTooltip) {
                const { trigger, element } = this.activeTooltip;

                if (trigger.isConnected) {
                    this.position(
                        trigger,
                        element,
                        trigger.dataset.tooltipPlacement || "top",
                        this.options.tooltipOffset
                    );
                } else {
                    this.hideTooltip("detached");
                }
            }

            if (this.activePopover) {
                const { trigger, element } = this.activePopover;

                if (trigger.isConnected) {
                    this.position(
                        trigger,
                        element,
                        trigger.dataset.popoverPlacement || "bottom",
                        this.options.popoverOffset
                    );
                } else {
                    this.hidePopover("detached");
                }
            }
        });
    }

    handleResize() {
        this.scheduleReposition();
    }

    handleScroll() {
        this.scheduleReposition();
    }

    cancelReposition() {
        if (this.resizeFrame === null) {
            return;
        }

        const win = this.getDocument()?.defaultView;

        win?.cancelAnimationFrame?.(this.resizeFrame);
        this.resizeFrame = null;
    }

    // ---------------------------------------------------------------------
    // Keyboard and utilities
    // ---------------------------------------------------------------------

    handleKeyDown(event) {
        if (event.key !== "Escape") {
            return;
        }

        const popoverClosed = this.hidePopover("escape");
        const tooltipClosed = this.hideTooltip("escape");

        if (popoverClosed || tooltipClosed) {
            event.preventDefault();
        }
    }

    closest(target, selector) {
        const element = this.getEventElement({ target });

        return element?.closest(selector) ?? null;
    }

    getEventElement(event) {
        const target = event.target;

        if (this.isElement(target)) {
            return target;
        }

        return target?.parentElement ?? null;
    }

    contains(root, element) {
        return root === element || Boolean(root.contains?.(element));
    }

    isElement(value) {
        return Boolean(value && value.nodeType === 1);
    }

    createId(prefix) {
        const crypto = this.getDocument()?.defaultView?.crypto;

        if (crypto?.randomUUID) {
            return `${prefix}-${crypto.randomUUID()}`;
        }

        return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    }

    getDocument() {
        return typeof document !== "undefined" ? document : null;
    }

    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }
}
