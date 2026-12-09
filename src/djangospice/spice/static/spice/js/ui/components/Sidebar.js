
/**
 * Sidebar
 *
 * Sidebar navigation and offcanvas component.
 *
 * Responsibilities:
 * - Manage sidebar visibility.
 * - Handle sidebar toggle and dismissal interactions.
 * - Manage the shared sidebar backdrop.
 * - Handle focus restoration.
 * - Dispatch sidebar DOM and application events.
 * - Participate in the application service lifecycle.
 * - Support dynamically inserted HTMX content.
 */

export class Sidebar {

    constructor() {
        this.app = null;

        this.activeSidebar = null;
        this.backdrop = null;
        this.closeTimer = null;

        // Lifecycle state.
        this.initialized = false;
        this.destroyed = false;

        this.handleAfterSwap = this.handleAfterSwap.bind(this);
    }

    // ---------------------------------------------------------
    // LIFECYCLE
    // ---------------------------------------------------------

    /**
     * Initialize sidebar component.
     */
    initialize(app) {
        if (this.initialized) {
            return this;
        }

        this.app = app ?? null;
        this.destroyed = false;

        this.initStates();

        document.addEventListener('click', this.handleClick);
        document.addEventListener('htmx:afterSwap', this.handleAfterSwap);

        this.initialized = true;

        return this;
    }

    /**
     * Mount sidebar components within a DOM root.
     */
    mount(root = document, app = this.app) {
        if (!root) return this;

        if (app) {
            this.app = app;
        }

        this.initStates(root);

        return this;
    }

    /**
     * Unmount sidebar components belonging to a DOM root.
     */
    unmount(root, app = this.app) {
        if (!root) return this;

        if (app) {
            this.app = app;
        }

        if (
            this.activeSidebar &&
            (
                root === this.activeSidebar ||
                root.contains?.(this.activeSidebar)
            )
        ) {
            this.hide(this.activeSidebar);
            this.hideBackdrop();
        }

        return this;
    }

    /**
     * Destroy component listeners and resources.
     */
    destroy(app = this.app) {
        if (this.destroyed) return;

        if (app) {
            this.app = app;
        }

        if (this.initialized) {
            document.removeEventListener('click', this.handleClick);

            document.removeEventListener(
                'htmx:afterSwap',
                this.handleAfterSwap
            );
        }

        clearTimeout(this.closeTimer);

        if (this.activeSidebar) {
            this.hide(this.activeSidebar);
        }

        if (this.backdrop) {
            this.backdrop.remove();
            this.backdrop = null;
        }

        this.activeSidebar = null;
        this.closeTimer = null;

        this.initialized = false;
        this.destroyed = true;
        this.app = null;

        return this;
    }

    // ---------------------------------------------------------
    // INITIALIZATION
    // ---------------------------------------------------------

    /**
     * Initialize sidebar states.
     */
    initStates(root = document) {
        root.querySelectorAll('[data-sidebar], aside[id]').forEach(sidebar => {
            if (sidebar.dataset.open === 'true') {
                this.show(sidebar);
            } else {
                this.hide(sidebar);
            }
        });
    }

    // ---------------------------------------------------------
    // EVENT HANDLING
    // ---------------------------------------------------------

    /**
     * Handle sidebar interactions.
     */
    handleClick = (e) => {

        // Sidebar toggle
        const toggle = e.target.closest('[data-toggle="sidebar"]');

        if (toggle) {
            this.handleToggle(toggle, e);
            return;
        }

        // No active sidebar
        if (!this.activeSidebar) return;

        // Click inside sidebar
        if (this.activeSidebar.contains(e.target)) return;

        // Click outside sidebar (mobile and desktop)
        this.close();
    };

    /**
     * Initialize content inserted through HTMX.
     */
    handleAfterSwap(event) {
        this.mount(event.target, this.app);
    }

    /**
     * Handle sidebar toggle.
     */
    handleToggle(toggle, e) {
        e.preventDefault();
        e.stopPropagation();

        const targetSelector = toggle.dataset.target || toggle.getAttribute('href');

        if (!targetSelector || targetSelector === '#') return;

        let sidebar;

        try {
            sidebar = document.querySelector(targetSelector);
        } catch {
            return;
        }

        if (!sidebar) return;

        if (this.activeSidebar === sidebar) {
            this.close(sidebar);
        } else {
            this.open(sidebar, toggle);
        }
    }

    // ---------------------------------------------------------
    // SIDEBAR OPERATIONS
    // ---------------------------------------------------------

    /**
     * Open sidebar.
     */
    open(sidebar, toggle = null) {
        if (!sidebar) return;

        if (this.activeSidebar && this.activeSidebar !== sidebar) {
            this.close(this.activeSidebar);
        }

        sidebar.__triggerElement = toggle;

        this.show(sidebar);
    }

    /**
     * Show sidebar.
     */
    show(sidebar) {
        if (!sidebar) return;

        clearTimeout(this.closeTimer);

        sidebar.classList.remove('-translate-x-full');
        sidebar.classList.add('translate-x-0');

        this.activeSidebar = sidebar;

        this.showBackdrop();

        this.publish('sidebar:shown', {
            sidebar,
            trigger: sidebar.__triggerElement ?? null,
        });

        sidebar.dispatchEvent(
            new CustomEvent('spice:sidebar:shown', { bubbles: true })
        );
    }

    /**
     * Close sidebar.
     */
    close(sidebar = this.activeSidebar) {
        if (!sidebar || this.activeSidebar !== sidebar) return;

        sidebar.classList.remove('translate-x-0');
        sidebar.classList.add('-translate-x-full');

        this.hideBackdrop();

        if (
            sidebar.__triggerElement &&
            document.body.contains(sidebar.__triggerElement)
        ) {
            sidebar.__triggerElement.focus();
        }

        this.activeSidebar = null;

        this.publish('sidebar:hidden', {
            sidebar,
            trigger: sidebar.__triggerElement ?? null,
        });

        sidebar.dispatchEvent(
            new CustomEvent('spice:sidebar:hidden', { bubbles: true })
        );
    }

    /**
     * Hide sidebar without animation events.
     */
    hide(sidebar) {
        if (!sidebar) return;

        sidebar.classList.remove('translate-x-0');
        sidebar.classList.add('-translate-x-full');

        if (this.activeSidebar === sidebar) {
            this.activeSidebar = null;
        }
    }

    // ---------------------------------------------------------
    // BACKDROP
    // ---------------------------------------------------------

    /**
     * Show or create sidebar backdrop.
     */
    showBackdrop() {
        let backdrop = document.querySelector('#spice-sidebar-backdrop');

        if (!backdrop) {
            backdrop = document.createElement('div');

            backdrop.id = 'spice-sidebar-backdrop';

            backdrop.className = [
                'fixed',
                'inset-0',
                'z-30',
                'bg-black/30',
                'lg:hidden',
                'pt-16',
                'transition-opacity',
                'opacity-0'
            ].join(' ');

            backdrop.setAttribute('data-sidebar-backdrop', '');

            document.body.appendChild(backdrop);
        } else {
            backdrop.classList.remove('hidden');
        }

        this.backdrop = backdrop;

        requestAnimationFrame(() => {
            backdrop.classList.remove('opacity-0');
        });
    }

    /**
     * Hide backdrop.
     */
    hideBackdrop() {
        if (!this.backdrop) return;

        const backdrop = this.backdrop;

        backdrop.classList.add('opacity-0');

        this.closeTimer = setTimeout(() => {
            if (this.activeSidebar) return;

            backdrop.classList.add('hidden');
        }, 200);
    }

    // ---------------------------------------------------------
    // APPLICATION EVENTS
    // ---------------------------------------------------------

    /**
     * Publish application-level events.
     */
    publish(eventName, detail) {
        this.app?.events?.emit(eventName, detail);
    }
}
