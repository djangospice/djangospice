
const MENU_SELECTOR = "[data-dropdown-menu]";
const TOGGLE_SELECTOR = '[data-toggle="dropdown"]';

const ITEM_SELECTOR = [
    '[role="menuitem"]',
    '[role="option"]',
    "a[href]",
    "button:not([disabled])",
    '[tabindex]:not([tabindex="-1"])',
].join(",");

const DEFAULT_OPTIONS = {
    closeOnOutsideClick: true,
    closeOnEscape: true,
    closeOthers: true,
};

export class Dropdown {

    constructor(options = {}) {
        this.options = {
            ...DEFAULT_OPTIONS,
            ...options,
        };

        this.app = null;

        this.initialized = false;
        this.destroyed = false;

        this.openMenus = new Set();
        this.menus = new Set();
        this.triggers = new WeakMap();

        this.handleClick = this.handleClick.bind(this);
        this.handleKeydown = this.handleKeydown.bind(this);
        this.handleAfterSwap = this.handleAfterSwap.bind(this);
    }

    /**
     * Initialize the service.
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
     * Mount dropdowns within a DOM root.
     */
    mount(root = this.getDocument(), app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        this.forEachMenu(root, (menu) => {
            this.initializeMenu(menu);
        });

        return this;
    }

    /**
     * Unmount dropdowns belonging to a DOM root.
     */
    unmount(root, app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        for (const menu of [...this.menus]) {
            if (root === menu || root.contains?.(menu)) {
                this.hide(menu, {
                    reason: "unmount",
                    restoreFocus: false,
                });

                this.menus.delete(menu);
            }
        }

        return this;
    }

    /**
     * Destroy the service.
     */
    destroy(app = this.app) {
        if (this.destroyed) {
            return this;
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

        for (const menu of [...this.menus]) {
            this.hide(menu, {
                reason: "destroy",
                restoreFocus: false,
            });
        }

        this.openMenus.clear();
        this.menus.clear();

        this.initialized = false;
        this.destroyed = true;
        this.app = null;

        return this;
    }

    /**
     * Initialize one dropdown menu.
     */
    initializeMenu(menu) {
        if (!this.isElement(menu) || !menu.matches(MENU_SELECTOR)) {
            return;
        }

        if (this.menus.has(menu)) {
            return;
        }

        this.menus.add(menu);

        const open = menu.dataset.open === "true";

        this.setVisibility(menu, open);

        if (open) {
            this.openMenus.add(menu);
        }

        const trigger = this.findTrigger(menu);

        if (trigger) {
            this.triggers.set(menu, trigger);
            this.syncTrigger(menu, open);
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

        const trigger = target.closest(TOGGLE_SELECTOR);

        if (trigger) {
            event.preventDefault();
            this.toggleFromTrigger(trigger, event);
            return;
        }

        if (this.options.closeOnOutsideClick) {
            this.closeOutside(target);
        }
    }

    /**
     * Handle keyboard interactions.
     */
    handleKeydown(event) {
        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const trigger = target.closest(TOGGLE_SELECTOR);
        const menu = target.closest(MENU_SELECTOR);

        if (event.key === "Escape") {
            const activeMenu = menu || this.getTopMenu();

            if (activeMenu && this.options.closeOnEscape) {
                event.preventDefault();

                this.hide(activeMenu, {
                    reason: "escape",
                    restoreFocus: true,
                });
            }

            return;
        }

        if (trigger) {
            if (
                event.key === "ArrowDown" ||
                event.key === "Enter" ||
                event.key === " "
            ) {
                event.preventDefault();

                const dropdownMenu = this.resolveMenu(trigger);

                if (!dropdownMenu) {
                    return;
                }

                this.triggers.set(dropdownMenu, trigger);

                if (!this.openMenus.has(dropdownMenu)) {
                    this.show(dropdownMenu, {
                        reason: "keyboard",
                        trigger,
                    });
                }

                this.focusFirstItem(dropdownMenu);
            }

            return;
        }

        if (!menu || !this.openMenus.has(menu)) {
            return;
        }

        switch (event.key) {
            case "ArrowDown":
                event.preventDefault();
                this.focusNextItem(menu, target, 1);
                break;

            case "ArrowUp":
                event.preventDefault();
                this.focusNextItem(menu, target, -1);
                break;

            case "Home":
                event.preventDefault();
                this.focusFirstItem(menu);
                break;

            case "End":
                event.preventDefault();
                this.focusLastItem(menu);
                break;
        }
    }

    /**
     * Initialize dynamically inserted HTMX content.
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
        const menu = this.resolveMenu(trigger);

        if (!menu) {
            return false;
        }

        this.initializeMenu(menu);
        this.triggers.set(menu, trigger);

        return this.toggle(menu, {
            reason: "trigger",
            trigger,
            event,
        });
    }

    /**
     * Toggle a dropdown menu.
     */
    toggle(menu, options = {}) {
        if (!this.isElement(menu) || !menu.matches(MENU_SELECTOR)) {
            return false;
        }

        this.initializeMenu(menu);

        if (this.openMenus.has(menu)) {
            return this.hide(menu, options);
        }

        return this.show(menu, options);
    }

    /**
     * Show a dropdown menu.
     */
    show(menu, options = {}) {
        if (!this.isElement(menu) || !menu.matches(MENU_SELECTOR)) {
            return false;
        }

        this.initializeMenu(menu);

        if (this.openMenus.has(menu)) {
            return false;
        }

        if (this.options.closeOthers) {
            this.closeAll({
                except: menu,
                reason: "replaced",
                restoreFocus: false,
            });
        }

        const trigger = options.trigger || this.findTrigger(menu);

        if (trigger) {
            this.triggers.set(menu, trigger);
        }

        this.setVisibility(menu, true);
        this.openMenus.add(menu);

        this.syncTrigger(menu, true);

        const detail = {
            menu,
            trigger,
            reason: options.reason ?? "programmatic",
        };

        this.publish("dropdown:shown", detail);

        this.dispatchDOMEvent(
            menu,
            "spice:dropdown:shown",
            detail
        );

        return true;
    }

    /**
     * Hide a dropdown menu.
     */
    hide(menu, options = {}) {
        if (!this.isElement(menu) || !this.openMenus.has(menu)) {
            return false;
        }

        this.openMenus.delete(menu);

        this.setVisibility(menu, false);
        this.syncTrigger(menu, false);

        const trigger = this.triggers.get(menu) || this.findTrigger(menu);

        if (options.restoreFocus && trigger?.isConnected) {
            trigger.focus();
        }

        const detail = {
            menu,
            trigger,
            reason: options.reason ?? "programmatic",
        };

        this.publish("dropdown:hidden", detail);

        this.dispatchDOMEvent(
            menu,
            "spice:dropdown:hidden",
            detail
        );

        return true;
    }

    /**
     * Set dropdown visibility consistently.
     */
    setVisibility(menu, visible) {
        menu.hidden = !visible;
        menu.classList.toggle("hidden", !visible);

        menu.dataset.open = String(visible);
        menu.setAttribute("aria-hidden", String(!visible));
    }

    /**
     * Close all open menus.
     */
    closeAll(options = {}) {
        for (const menu of [...this.openMenus]) {
            if (menu === options.except) {
                continue;
            }

            this.hide(menu, {
                reason: options.reason ?? "close-all",
                restoreFocus: options.restoreFocus ?? false,
            });
        }
    }

    /**
     * Close menus when clicking outside them.
     */
    closeOutside(target) {
        for (const menu of [...this.openMenus]) {
            const trigger = this.triggers.get(menu) || this.findTrigger(menu);

            if (
                menu.contains(target) ||
                trigger?.contains(target)
            ) {
                continue;
            }

            this.hide(menu, {
                reason: "outside-click",
                restoreFocus: false,
            });
        }
    }

    /**
     * Resolve a menu from its trigger.
     */
    resolveMenu(trigger) {
        const selector =
            trigger.dataset.target ||
            trigger.getAttribute("href");

        if (selector && selector !== "#") {
            try {
                const menu = trigger.ownerDocument.querySelector(selector);

                return menu?.matches(MENU_SELECTOR) ? menu : null;
            } catch {
                return null;
            }
        }

        const sibling = trigger.nextElementSibling;

        if (sibling?.matches(MENU_SELECTOR)) {
            return sibling;
        }

        return trigger
            .closest("[data-dropdown]")
            ?.querySelector(MENU_SELECTOR) ?? null;
    }

    /**
     * Find a trigger associated with a menu.
     */
    findTrigger(menu) {
        const explicitSelector = menu.dataset.toggleTarget;

        if (explicitSelector) {
            try {
                return menu.ownerDocument.querySelector(explicitSelector);
            } catch {
                return null;
            }
        }

        const wrapper = menu.closest("[data-dropdown-wrapper]") || menu.parentElement;

        return wrapper?.querySelector(TOGGLE_SELECTOR) ?? null;
    }

    /**
     * Synchronize trigger accessibility and visual state.
     */
    syncTrigger(menu, expanded) {
        const trigger = this.triggers.get(menu) || this.findTrigger(menu);

        if (!trigger) {
            return;
        }

        trigger.setAttribute("aria-expanded", String(expanded));

        if (!trigger.hasAttribute("aria-haspopup")) {
            trigger.setAttribute("aria-haspopup", "true");
        }

        const chevron = trigger.querySelector(
            "[data-dropdown-chevron], [data-chevron]"
        );

        chevron?.classList.toggle("rotate-180", expanded);
    }

    /**
     * Return the most recently opened menu.
     */
    getTopMenu() {
        return [...this.openMenus].at(-1) ?? null;
    }

    /**
     * Get visible, enabled menu items.
     */
    getItems(menu) {
        return [...menu.querySelectorAll(ITEM_SELECTOR)].filter(item => {
            return (
                !item.disabled &&
                item.getAttribute("aria-hidden") !== "true" &&
                item.getClientRects().length > 0
            );
        });
    }

    focusFirstItem(menu) {
        this.getItems(menu)[0]?.focus();
    }

    focusLastItem(menu) {
        this.getItems(menu).at(-1)?.focus();
    }

    focusNextItem(menu, current, direction) {
        const items = this.getItems(menu);

        if (!items.length) {
            return;
        }

        let index = items.indexOf(current);

        if (index === -1) {
            index = direction > 0 ? -1 : 0;
        }

        const nextIndex =
            (index + direction + items.length) % items.length;

        items[nextIndex].focus();
    }

    /**
     * Iterate menus within a DOM root, including the root itself.
     */
    forEachMenu(root, callback) {
        if (this.isElement(root) && root.matches(MENU_SELECTOR)) {
            callback(root);
        }

        root.querySelectorAll?.(MENU_SELECTOR).forEach(callback);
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

    /**
     * Publish through the application event bus.
     */
    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }

    /**
     * Dispatch a DOM custom event.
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
