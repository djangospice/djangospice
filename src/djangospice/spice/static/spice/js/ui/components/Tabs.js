
const TAB_SELECTOR = '[data-toggle="tab"]';
const TABLIST_SELECTOR = '[role="tablist"], [data-tabs]';

export class Tabs {
    constructor(options = {}) {
        this.options = {
            keyboardNavigation: true,
            wrapNavigation: true,
            ...options,
        };

        this.app = null;
        this.initialized = false;
        this.destroyed = false;

        this.activeTabs = new Map();

        this.handleClick = this.handleClick.bind(this);
        this.handleKeydown = this.handleKeydown.bind(this);
        this.handleHashChange = this.handleHashChange.bind(this);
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

        doc.defaultView?.addEventListener(
            "hashchange",
            this.handleHashChange
        );

        this.initialized = true;

        return this;
    }

    /**
     * Initialize tab groups within a DOM root.
     */
    mount(root = this.getDocument(), app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        this.forEachTabGroup(root, (group) => {
            this.initializeGroup(group);
        });

        // Also support tab triggers that do not have an explicit
        // data-tabs or role=tablist wrapper.
        if (this.isTab(root)) {
            this.initializeStandaloneTab(root);
        }

        root.querySelectorAll?.(TAB_SELECTOR).forEach((tab) => {
            if (!this.getTabGroup(tab)) {
                this.initializeStandaloneTab(tab);
            }
        });

        return this;
    }

    /**
     * Release tab resources belonging to a DOM root.
     */
    unmount(root, app = this.app) {
        if (!root) {
            return this;
        }

        if (app) {
            this.app = app;
        }

        for (const [group, activeTab] of [...this.activeTabs.entries()]) {
            if (
                root === group ||
                root.contains?.(group) ||
                root === activeTab ||
                root.contains?.(activeTab)
            ) {
                this.activeTabs.delete(group);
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
            doc.removeEventListener("keydown", this.handleKeydown);
            doc.removeEventListener("htmx:afterSwap", this.handleAfterSwap);

            doc.defaultView?.removeEventListener(
                "hashchange",
                this.handleHashChange
            );
        }

        this.activeTabs.clear();

        this.initialized = false;
        this.destroyed = true;
        this.app = null;
    }

    /**
     * Initialize a tab group.
     */
    initializeGroup(group) {
        if (!this.isElement(group)) {
            return;
        }

        const tabs = this.getTabs(group);

        if (!tabs.length) {
            return;
        }

        const activeTab =
            tabs.find((tab) => this.isActive(tab)) ||
            tabs.find((tab) => !this.isDisabled(tab));

        if (!activeTab) {
            return;
        }

        const hashTab = this.findTabFromHash(tabs);
        const selectedTab = hashTab || activeTab;

        this.activate(selectedTab, {
            reason: "initialization",
            emit: false,
            updateHash: false,
        });

        if (selectedTab === activeTab && this.shouldSyncHash(selectedTab)) {
            this.updateHash(selectedTab, false);
        }
    }

    /**
     * Initialize a standalone tab trigger.
     */
    initializeStandaloneTab(tab) {
        if (!this.isTab(tab)) {
            return;
        }

        const active = this.isActive(tab);

        this.syncTab(tab, active);

        const pane = this.resolveTarget(tab);

        if (pane) {
            pane.hidden = !active;
            pane.setAttribute("aria-hidden", String(!active));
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

        const tab = target.closest(TAB_SELECTOR);

        if (!tab || this.isDisabled(tab)) {
            return;
        }

        event.preventDefault();

        this.activate(tab, {
            reason: "click",
            updateHash: true,
        });
    }

    /**
     * Handle keyboard navigation.
     */
    handleKeydown(event) {
        if (!this.options.keyboardNavigation) {
            return;
        }

        const target = this.getEventElement(event);

        if (!target) {
            return;
        }

        const tab = target.closest(TAB_SELECTOR);

        if (!tab) {
            return;
        }

        const group = this.getTabGroup(tab);
        const tabs = group
            ? this.getTabs(group)
            : [tab];

        const enabledTabs = tabs.filter(
            (item) => !this.isDisabled(item)
        );

        if (!enabledTabs.length) {
            return;
        }

        let nextTab = null;
        const index = enabledTabs.indexOf(tab);

        const horizontal =
            group?.getAttribute("aria-orientation") !== "vertical";

        switch (event.key) {
            case "ArrowRight":
                if (!horizontal) return;
                nextTab = this.getNextTab(enabledTabs, index, 1);
                break;

            case "ArrowLeft":
                if (!horizontal) return;
                nextTab = this.getNextTab(enabledTabs, index, -1);
                break;

            case "ArrowDown":
                if (horizontal) return;
                nextTab = this.getNextTab(enabledTabs, index, 1);
                break;

            case "ArrowUp":
                if (horizontal) return;
                nextTab = this.getNextTab(enabledTabs, index, -1);
                break;

            case "Home":
                nextTab = enabledTabs[0];
                break;

            case "End":
                nextTab = enabledTabs.at(-1);
                break;

            default:
                return;
        }

        if (!nextTab) {
            return;
        }

        event.preventDefault();

        this.activate(nextTab, {
            reason: "keyboard",
            updateHash: true,
        });

        nextTab.focus();
    }

    /**
     * Handle URL hash changes.
     */
    handleHashChange() {
        const hash = this.getCurrentHash();

        if (!hash) {
            return;
        }

        const doc = this.getDocument();

        if (!doc) {
            return;
        }

        let target;

        try {
            target = doc.querySelector(hash);
        } catch {
            return;
        }

        if (!target) {
            return;
        }

        const tabs = [...doc.querySelectorAll(TAB_SELECTOR)];

        const tab = tabs.find((item) => {
            return this.resolveTarget(item) === target;
        });

        if (tab && !this.isDisabled(tab)) {
            this.activate(tab, {
                reason: "hashchange",
                updateHash: false,
            });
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
     * Activate a tab.
     */
    activate(tab, options = {}) {
        if (!this.isTab(tab) || this.isDisabled(tab)) {
            return false;
        }

        const group = this.getTabGroup(tab);
        const pane = this.resolveTarget(tab);

        if (!pane) {
            return false;
        }

        const tabs = group
            ? this.getTabs(group)
            : [tab];

        const previousTab = tabs.find(
            (item) => this.isActive(item)
        ) ?? null;

        if (previousTab === tab && this.isActive(tab)) {
            return false;
        }

        const previousPane = previousTab
            ? this.resolveTarget(previousTab)
            : null;

        // Deactivate tabs belonging to this group only.
        for (const item of tabs) {
            const active = item === tab;

            this.syncTab(item, active);

            const itemPane = this.resolveTarget(item);

            if (itemPane) {
                this.syncPane(itemPane, active);
            }
        }

        // Track the selected tab for this group.
        if (group) {
            this.activeTabs.set(group, tab);
        }

        // Optional URL hash synchronization.
        if (
            options.updateHash !== false &&
            this.shouldSyncHash(tab)
        ) {
            this.updateHash(tab, true);
        }

        const detail = {
            tab,
            pane,
            previousTab,
            previousPane,
            group,
            reason: options.reason ?? "programmatic",
        };

        if (options.emit !== false) {
            this.publish("tab:shown", detail);

            this.dispatchDOMEvent(
                tab,
                "spice:tab:shown",
                detail
            );
        }

        return true;
    }

    /**
     * Synchronize tab ARIA and active state.
     */
    syncTab(tab, active) {
        tab.setAttribute("role", "tab");
        tab.setAttribute("aria-selected", String(active));
        tab.setAttribute("tabindex", active ? "0" : "-1");

        tab.dataset.state = active ? "active" : "inactive";

        const pane = this.resolveTarget(tab);

        if (pane && !tab.hasAttribute("aria-controls")) {
            if (pane.id) {
                tab.setAttribute("aria-controls", pane.id);
            }
        }
    }

    /**
     * Synchronize tab panel state.
     */
    syncPane(pane, active) {
        pane.hidden = !active;
        pane.setAttribute("aria-hidden", String(!active));

        if (!pane.hasAttribute("role")) {
            pane.setAttribute("role", "tabpanel");
        }

        if (!pane.hasAttribute("tabindex")) {
            pane.setAttribute("tabindex", "0");
        }
    }

    /**
     * Get tabs directly belonging to a tab group.
     *
     * Nested tab groups are excluded.
     */
    getTabs(group) {
        return [...group.querySelectorAll(TAB_SELECTOR)].filter((tab) => {
            return this.getTabGroup(tab) === group;
        });
    }

    /**
     * Find the nearest tab group.
     */
    getTabGroup(tab) {
        return tab.closest(TABLIST_SELECTOR);
    }

    /**
     * Resolve target pane from data-target or href.
     */
    resolveTarget(tab) {
        const selector =
            tab.dataset.target ||
            tab.getAttribute("href");

        if (!selector || selector === "#") {
            return null;
        }

        try {
            return tab.ownerDocument.querySelector(selector);
        } catch {
            return null;
        }
    }

    /**
     * Find the tab associated with the current URL hash.
     */
    findTabFromHash(tabs) {
        const hash = this.getCurrentHash();

        if (!hash) {
            return null;
        }

        let target;

        try {
            target = this.getDocument()?.querySelector(hash);
        } catch {
            return null;
        }

        if (!target) {
            return null;
        }

        return tabs.find((tab) => {
            return (
                !this.isDisabled(tab) &&
                this.resolveTarget(tab) === target
            );
        }) ?? null;
    }

    /**
     * Check whether hash synchronization is enabled.
     */
    shouldSyncHash(tab) {
        const group = this.getTabGroup(tab);

        return (
            tab.dataset.syncHash === "true" ||
            group?.dataset.syncHash === "true"
        );
    }

    /**
     * Update browser URL without triggering a page jump.
     */
    updateHash(tab, push = false) {
        const selector =
            tab.dataset.target ||
            tab.getAttribute("href");

        if (!selector?.startsWith("#")) {
            return;
        }

        const win = tab.ownerDocument.defaultView;

        if (!win?.history) {
            return;
        }

        const url = new URL(win.location.href);
        url.hash = selector.slice(1);

        if (push) {
            win.history.pushState(null, "", url);
        } else {
            win.history.replaceState(null, "", url);
        }
    }

    /**
     * Return the current URL hash.
     */
    getCurrentHash() {
        const hash = this.getDocument()?.defaultView?.location?.hash;

        return hash || null;
    }

    /**
     * Get the next tab using keyboard navigation.
     */
    getNextTab(tabs, currentIndex, direction) {
        if (!tabs.length) {
            return null;
        }

        let nextIndex = currentIndex + direction;

        if (this.options.wrapNavigation) {
            nextIndex = (nextIndex + tabs.length) % tabs.length;
        } else {
            nextIndex = Math.max(
                0,
                Math.min(nextIndex, tabs.length - 1)
            );
        }

        return tabs[nextIndex] ?? null;
    }

    /**
     * Initialize all tab groups in a root.
     */
    forEachTabGroup(root, callback) {
        if (
            this.isElement(root) &&
            root.matches(TABLIST_SELECTOR)
        ) {
            callback(root);
        }

        root.querySelectorAll?.(TABLIST_SELECTOR).forEach(callback);
    }

    isActive(tab) {
        return (
            tab.dataset.state === "active" ||
            tab.getAttribute("aria-selected") === "true"
        );
    }

    isDisabled(tab) {
        return (
            tab.disabled === true ||
            tab.getAttribute("aria-disabled") === "true" ||
            tab.dataset.disabled === "true"
        );
    }

    isTab(element) {
        return this.isElement(element) && element.matches(TAB_SELECTOR);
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
