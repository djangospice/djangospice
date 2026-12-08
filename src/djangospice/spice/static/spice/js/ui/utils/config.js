
/**
 *
 * Shared utilities for UI custom elements and navigation.
 */

export const DEFAULTS = Object.freeze({
    target: "spice-app",
    select: "spice-app",
    swap: "innerHTML show:window:top",
    transition: false,
    preload: false,
    pushUrl: true,
});

export const HTTP_METHODS = new Set([
    "get",
    "post",
    "put",
    "patch",
    "delete",
]);

export const CONTAINER_SELECTOR = [
    "spice-app",
    "spice-nav",
    "spice-boost",
    "[spice-boost]",
].join(",");

export const ROUTER_EVENTS = Object.freeze({
    READY: "spice:router:ready",
    BEFORE_NAVIGATE: "spice:router:before-navigate",
    BEFORE_SWAP: "spice:router:before-swap",
    AFTER_SWAP: "spice:router:after-swap",
    NAVIGATE: "spice:router:navigate",
    LOCATION_CHANGE: "spice:router:location-change",
    NAVIGATION_ERROR: "spice:router:navigation-error",
    LOADING: "spice:router:loading",
    LOADED: "spice:router:loaded",
});

export const UI_EVENTS = Object.freeze({
    APP_CONNECTED: "spice:app:connected",
    ELEMENT_REGISTERED: "spice:element:registered",
});

/**
 * Resolve a document from an element or an explicit document.
 */
export function getDocument(element = null) {
    if (element?.ownerDocument) {
        return element.ownerDocument;
    }

    if (element?.nodeType === 9) {
        return element;
    }

    return typeof document !== "undefined" ? document : null;
}

/**
 * Resolve a window from an element or document.
 */
export function getWindow(element = null) {
    const doc = getDocument(element);

    return doc?.defaultView ||
        (typeof window !== "undefined" ? window : null);
}

/**
 * Dispatch a CustomEvent.
 */
export function emit(target, name, detail = {}, options = {}) {
    const doc = getDocument(target);
    const win = getWindow(target);

    const eventTarget = target || doc;

    if (!eventTarget || !win?.CustomEvent) {
        return false;
    }

    const event = new win.CustomEvent(name, {
        bubbles: options.bubbles ?? true,
        composed: options.composed ?? true,
        cancelable: options.cancelable ?? false,
        detail,
    });

    return eventTarget.dispatchEvent(event);
}

/**
 * Parse HTML-style boolean attributes.
 *
 * Examples:
 *   parseBoolean(null, false)   => false
 *   parseBoolean("", false)     => true
 *   parseBoolean("true")        => true
 *   parseBoolean("false")       => false
 */
export function parseBoolean(value, fallback = false) {
    if (value === null || value === undefined) {
        return fallback;
    }

    if (typeof value === "boolean") {
        return value;
    }

    const normalized = String(value).trim().toLowerCase();

    if (normalized === "") {
        return true;
    }

    return ![
        "false",
        "0",
        "off",
        "no",
    ].includes(normalized);
}

/**
 * Normalize a URL pathname.
 */
export function normalizePath(path) {
    if (!path) {
        return "/";
    }

    let result = String(path).replace(/\/+/g, "/");

    if (result.length > 1) {
        result = result.replace(/\/+$/, "");
    }

    return result || "/";
}

/**
 * Resolve a URL safely.
 */
export function resolveURL(value, element = null) {
    if (!value) {
        return null;
    }

    const win = getWindow(element);

    if (!win?.location) {
        return null;
    }

    try {
        return new win.URL(value, win.location.href);
    } catch {
        return null;
    }
}

/**
 * Determine whether a URL belongs to the current origin.
 */
export function isInternalURL(value, element = null) {
    const win = getWindow(element);
    const url = resolveURL(value, element);

    if (!url || !win?.location) {
        return false;
    }

    return (
        ["http:", "https:"].includes(url.protocol) &&
        url.origin === win.location.origin
    );
}

/**
 * Determine whether an anchor should be enhanced by SpiceRouter.
 */
export function shouldEnhanceAnchor(anchor) {
    if (!anchor?.hasAttribute?.("href")) {
        return false;
    }

    const href = anchor.getAttribute("href");

    if (!href || href.startsWith("#")) {
        return false;
    }

    const win = getWindow(anchor);
    const url = resolveURL(href, anchor);

    if (!url || !win?.location) {
        return false;
    }

    // Ignore same-page hash navigation.
    if (
        url.origin === win.location.origin &&
        url.pathname === win.location.pathname &&
        url.search === win.location.search &&
        Boolean(url.hash)
    ) {
        return false;
    }

    if (!isInternalURL(url.href, anchor)) {
        return false;
    }

    if (
        anchor.hasAttribute("download") ||
        anchor.target === "_blank" ||
        anchor.relList?.contains("external") ||
        anchor.getAttribute("hx-boost") === "false" ||
        anchor.getAttribute("data-spice-router") === "false"
    ) {
        return false;
    }

    return true;
}

/**
 * Read an attribute from an element.
 */
export function getAttribute(element, name, fallback = null) {
    if (!element?.hasAttribute?.(name)) {
        return fallback;
    }

    return element.getAttribute(name);
}

/**
 * Read a boolean attribute.
 */
export function getBooleanAttribute(element, name, fallback = false) {
    return parseBoolean(
        getAttribute(element, name),
        fallback
    );
}

/**
 * Resolve configuration inherited from ancestor containers.
 *
 * Configuration precedence:
 *
 * 1. Defaults
 * 2. Outer container
 * 3. Inner container
 * 4. Request element
 *
 * Request element attributes:
 *   hx-target
 *   hx-select
 *   hx-swap
 *   hx-push-url
 *
 * Container attributes:
 *   target
 *   select
 *   swap
 *   transition
 *   preload
 *   push-url
 */
export function resolveConfig(element) {
    const config = { ...DEFAULTS };

    if (!element) {
        return config;
    }

    const containers = [];

    let current = element;

    while (
        current &&
        current.nodeType === 1
    ) {
        if (current.matches?.(CONTAINER_SELECTOR)) {
            containers.push(current);
        }

        current = current.parentElement;
    }

    // Apply configuration from outermost to innermost.
    containers.reverse();

    const apply = (source, isRequestElement = false) => {
        if (!source?.getAttribute) {
            return;
        }

        const attributes = isRequestElement
            ? {
                target: "hx-target",
                select: "hx-select",
                swap: "hx-swap",
                pushUrl: "hx-push-url",
            }
            : {
                target: "target",
                select: "select",
                swap: "swap",
                transition: "transition",
                preload: "preload",
                pushUrl: "push-url",
            };

        for (const [key, attribute] of Object.entries(attributes)) {
            if (!source.hasAttribute(attribute)) {
                continue;
            }

            const value = source.getAttribute(attribute);

            if (key === "transition" || key === "preload" || key === "pushUrl") {
                config[key] = parseBoolean(value, config[key]);
            } else if (value !== null && value.trim() !== "") {
                config[key] = value.trim();
            }
        }
    };

    containers.forEach(container => apply(container));

    // Request-specific settings take precedence.
    apply(element, true);

    // Normalize dependent values.
    config.target ||= DEFAULTS.target;
    config.select ||= config.target;
    config.swap ||= DEFAULTS.swap;

    return config;
}

/**
 * Copy attributes from one element to another.
 *
 * Internal implementation attributes are excluded.
 */
export function copyAttributes(
    source,
    destination,
    excluded = new Set()
) {
    if (!source?.attributes || !destination?.setAttribute) {
        return destination;
    }

    for (const attribute of Array.from(source.attributes)) {
        const name = attribute.name;

        if (
            excluded.has(name) ||
            name.startsWith("data-spice-internal-")
        ) {
            continue;
        }

        destination.setAttribute(name, attribute.value);
    }

    return destination;
}

/**
 * Safely query an element.
 */
export function querySelector(root, selector) {
    if (!root?.querySelector || !selector) {
        return null;
    }

    try {
        return root.querySelector(selector);
    } catch {
        return null;
    }
}

/**
 * Safely query multiple elements.
 */
export function querySelectorAll(root, selector) {
    if (!root?.querySelectorAll || !selector) {
        return [];
    }

    try {
        return Array.from(root.querySelectorAll(selector));
    } catch {
        return [];
    }
}

/**
 * Check whether a node is connected to the document.
 */
export function isConnected(element) {
    return Boolean(element?.isConnected);
}

/**
 * Process an element with HTMX when available.
 */
export function processHTMX(element) {
    const win = getWindow(element);

    if (!element || !win?.htmx?.process) {
        return false;
    }

    win.htmx.process(element);

    return true;
}

/**
 * Build the effective HTMX swap expression.
 */
export function resolveSwap(config = {}) {
    const swap = config.swap || DEFAULTS.swap;

    if (!config.transition) {
        return swap;
    }

    if (/\btransition\s*:/.test(swap)) {
        return swap;
    }

    return `${swap} transition:true`;
}

/**
 * Apply common navigation attributes to an HTMX element.
 */
export function applyNavigationConfig(element, config = {}) {
    if (!element) {
        return element;
    }

    element.setAttribute(
        "hx-target",
        config.target || DEFAULTS.target
    );

    element.setAttribute(
        "hx-select",
        config.select || config.target || DEFAULTS.select
    );

    element.setAttribute(
        "hx-swap",
        resolveSwap(config)
    );

    return element;
}
