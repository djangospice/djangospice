
const TOAST_CONTAINER_SELECTOR = 'spice-toast';
const TOAST_TEMPLATE_SELECTOR = 'template';
const TOAST_SELECTOR = '[data-toast]';
const TOAST_MESSAGE_SELECTOR = '[data-toast-message]';

const TOAST_DISMISS_SELECTOR = [
    '[data-dismiss="toast"]',
    '[data-dismiss="alert"]'
].join(', ');

const TOAST_DISMISS_TOAST_SELECTOR = '[data-dismiss="toast"]';
const TOAST_DISMISS_ALERT_SELECTOR = '[data-dismiss="alert"]';
const ALERT_SELECTOR = '[data-alert]';

const TOAST_EVENT_SHOW_ALERT = 'show-alert';
const TOAST_EVENT_HTMX_AFTER_SWAP = 'htmx:afterSwap';
const TOAST_EVENT_HTMX_BEFORE_CLEANUP = 'htmx:beforeCleanupElement';

const TOAST_INITIALIZED_ATTRIBUTE = 'initialized';
const TOAST_TIMER_ATTRIBUTE = 'timer';
const TOAST_DISMISSING_ATTRIBUTE = 'dismissing';
const TOAST_DURATION_ATTRIBUTE = 'duration';

const TOAST_DEFAULT_DURATION = 5000;
const TOAST_DISMISS_DURATION = 200;
const ALERT_DISMISS_DURATION = 150;

const TOAST_ENTER_CLASSES = [
    'translate-y-2',
    'translate-y-4',
    'opacity-0'
];

const TOAST_EXIT_CLASSES = [
    'translate-y-2',
    'opacity-0'
];

const ALERT_EXIT_CLASSES = [
    'opacity-0',
    'scale-95',
    'transition-all',
    'duration-150'
];

/**
 * Toast
 *
 * Handles:
 * - Programmatic toast notifications
 * - Server-rendered toast initialization
 * - Toast and alert dismissal
 * - Automatic toast dismissal
 * - HTMX content lifecycle
 * - Timer cleanup
 */

export class Toast {

    constructor() {
        this.app = null;
        this.initialized = false;
        this.destroyed = false;
    }

    // ---------------------------------------------------------
    // LIFECYCLE
    // ---------------------------------------------------------

    /**
     * Initialize toast component.
     */
    initialize(app) {
        if (this.initialized) return this;

        this.app = app ?? null;
        this.destroyed = false;

        this.initStates();

        document.addEventListener('click', this.handleClick);

        document.body.addEventListener(
            TOAST_EVENT_SHOW_ALERT,
            this.handleShowAlert
        );

        document.addEventListener(
            TOAST_EVENT_HTMX_AFTER_SWAP,
            this.handleAfterSwap
        );

        document.addEventListener(
            TOAST_EVENT_HTMX_BEFORE_CLEANUP,
            this.handleBeforeCleanup
        );

        this.initialized = true;

        return this;
    }

    /**
     * Mount toast components within a DOM root.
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
     * Clean up toast timers before a DOM root is removed.
     */
    unmount(root, app = this.app) {
        if (!root) return this;

        if (app) {
            this.app = app;
        }

        this.destroyToasts(root);

        return this;
    }

    /**
     * Destroy component listeners and timers.
     */
    destroy(app = this.app) {
        if (this.destroyed) return this;

        if (app) {
            this.app = app;
        }

        if (this.initialized) {
            document.removeEventListener('click', this.handleClick);

            document.body.removeEventListener(
                TOAST_EVENT_SHOW_ALERT,
                this.handleShowAlert
            );

            document.removeEventListener(
                TOAST_EVENT_HTMX_AFTER_SWAP,
                this.handleAfterSwap
            );

            document.removeEventListener(
                TOAST_EVENT_HTMX_BEFORE_CLEANUP,
                this.handleBeforeCleanup
            );
        }

        this.destroyToasts(document);

        this.initialized = false;
        this.destroyed = true;
        this.app = null;

        return this;
    }

    // ---------------------------------------------------------
    // TOAST OPERATIONS
    // ---------------------------------------------------------

    /**
     * Show a programmatic toast.
     *
     * @param {Object} options
     * @param {string} options.message
     * @param {string} options.type
     * @param {number} options.duration
     */
    show({
        message = '',
        type = 'info',
        duration = TOAST_DEFAULT_DURATION
    } = {}) {
        const container = document.querySelector(
            TOAST_CONTAINER_SELECTOR
        );

        const template = container?.querySelector(
            TOAST_TEMPLATE_SELECTOR
        );

        if (!container || !template) {
            console.warn('Toast container or template is missing.');
            return null;
        }

        const fragment = template.content.cloneNode(true);
        const toast = fragment.querySelector(TOAST_SELECTOR);

        if (!toast) {
            console.warn(
                'Toast template must contain an element with [data-toast].'
            );

            return null;
        }

        toast.dataset.type = type;

        const messageElement = toast.querySelector(
            TOAST_MESSAGE_SELECTOR
        );

        if (messageElement) {
            messageElement.textContent = message;
        }

        if (duration !== undefined && duration !== null) {
            toast.dataset.duration = String(duration);
        }

        container.appendChild(fragment);

        this.initToasts(toast);

        return toast;
    }

    /**
     * Initialize toast states.
     */
    initStates(root = document) {
        this.initToasts(root);
    }

    /**
     * Initialize server-rendered and dynamically inserted toasts.
     */
    initToasts(root = document) {
        if (!root) return;

        const toasts = [];

        if (root.matches?.(TOAST_SELECTOR)) {
            toasts.push(root);
        }

        if (typeof root.querySelectorAll === 'function') {
            toasts.push(...root.querySelectorAll(TOAST_SELECTOR));
        }

        toasts.forEach(toast => {
            if (toast.dataset[TOAST_INITIALIZED_ATTRIBUTE] === 'true') {
                return;
            }

            toast.dataset[TOAST_INITIALIZED_ATTRIBUTE] = 'true';

            requestAnimationFrame(() => {
                if (!toast.isConnected) return;

                toast.classList.remove(...TOAST_ENTER_CLASSES);
            });

            const duration = toast.dataset[TOAST_DURATION_ATTRIBUTE] === undefined
                ? TOAST_DEFAULT_DURATION
                : Number.parseInt(
                    toast.dataset[TOAST_DURATION_ATTRIBUTE],
                    10
                );

            if (Number.isFinite(duration) && duration > 0) {
                toast.dataset[TOAST_TIMER_ATTRIBUTE] = setTimeout(() => {
                    this.dismiss(toast);
                }, duration);
            }
        });
    }

    // ---------------------------------------------------------
    // EVENT HANDLING
    // ---------------------------------------------------------

    /**
     * Handle programmatic toast notifications.
     */
    handleShowAlert = (event) => {
        this.show(event.detail);
    };

    /**
     * Handle toast and alert dismissal.
     */
    handleClick = (e) => {
        const dismiss = e.target.closest(TOAST_DISMISS_SELECTOR);

        if (!dismiss) return;

        e.preventDefault();

        this.handleDismiss(dismiss);
    };

    /**
     * Handle dynamically inserted HTMX content.
     */
    handleAfterSwap = (event) => {
        this.mount(event.target, this.app);
    };

    /**
     * Handle elements before HTMX removes them.
     */
    handleBeforeCleanup = (event) => {
        const root = event.detail?.elt;

        if (root) {
            this.unmount(root, this.app);
        }
    };

    /**
     * Dismiss a toast or alert.
     */
    handleDismiss(target) {
        if (target.matches(TOAST_DISMISS_TOAST_SELECTOR)) {
            const toast = target.closest(TOAST_SELECTOR);

            if (toast) {
                this.dismiss(toast);
                return true;
            }
        }

        if (target.matches(TOAST_DISMISS_ALERT_SELECTOR)) {
            const alert = target.closest(ALERT_SELECTOR);

            if (alert) {
                this.dismissAlert(alert);
                return true;
            }
        }

        return false;
    }

    // ---------------------------------------------------------
    // DISMISSAL
    // ---------------------------------------------------------

    /**
     * Dismiss toast with animation.
     */
    dismiss(toast) {
        if (
            !toast ||
            toast.dataset[TOAST_DISMISSING_ATTRIBUTE] === 'true'
        ) {
            return;
        }

        toast.dataset[TOAST_DISMISSING_ATTRIBUTE] = 'true';

        if (toast.dataset[TOAST_TIMER_ATTRIBUTE]) {
            clearTimeout(
                Number(toast.dataset[TOAST_TIMER_ATTRIBUTE])
            );

            delete toast.dataset[TOAST_TIMER_ATTRIBUTE];
        }

        toast.classList.add(...TOAST_EXIT_CLASSES);

        setTimeout(() => {
            toast.remove();
        }, TOAST_DISMISS_DURATION);
    }

    /**
     * Dismiss alert with animation.
     */
    dismissAlert(alert) {
        if (
            !alert ||
            alert.dataset[TOAST_DISMISSING_ATTRIBUTE] === 'true'
        ) {
            return;
        }

        alert.dataset[TOAST_DISMISSING_ATTRIBUTE] = 'true';

        alert.classList.add(...ALERT_EXIT_CLASSES);

        setTimeout(() => {
            alert.remove();
        }, ALERT_DISMISS_DURATION);
    }

    // ---------------------------------------------------------
    // CLEANUP
    // ---------------------------------------------------------

    /**
     * Clean up toast timers within a DOM root.
     */
    destroyToasts(root = document) {
        if (!root) return;

        const toasts = [];

        if (root.matches?.(TOAST_SELECTOR)) {
            toasts.push(root);
        }

        if (typeof root.querySelectorAll === 'function') {
            toasts.push(...root.querySelectorAll(TOAST_SELECTOR));
        }

        toasts.forEach(toast => {
            if (toast.dataset[TOAST_TIMER_ATTRIBUTE]) {
                clearTimeout(
                    Number(toast.dataset[TOAST_TIMER_ATTRIBUTE])
                );

                delete toast.dataset[TOAST_TIMER_ATTRIBUTE];
            }
        });
    }
}
