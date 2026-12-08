
import { SpiceApp } from "./SpiceApp.js";
import { SpiceNav } from "./SpiceNav.js";
import { SpiceBoost } from "./SpiceBoost.js";
import { SpiceLink } from "./SpiceLink.js";
import { SpiceButton } from "./SpiceButton.js";
import { SpiceLoading } from "./SpiceLoading.js";
import { SpiceToast } from "./SpiceToast.js";


const ELEMENTS = Object.freeze({
    "spice-app": SpiceApp,
    "spice-nav": SpiceNav,
    "spice-boost": SpiceBoost,
    "spice-link": SpiceLink,
    "spice-button": SpiceButton,
    "spice-loading": SpiceLoading,
    "spice-toast": SpiceToast,
});


/**
 * Register one custom element.
 *
 * @param {string} name
 * @param {CustomElementConstructor} ElementClass
 * @param {CustomElementRegistry} registry
 * @returns {CustomElementConstructor}
 */
export function registerElement(name, ElementClass, registry = globalThis.customElements) {
    if (!registry) {
        throw new Error(
            "Custom Elements API is not available in this environment."
        );
    }

    if (registry.get(name)) {
        return registry.get(name);
    }

    registry.define(name, ElementClass);

    return ElementClass;
}


/**
 * Register all built-in Spice elements.
 *
 * @param {Object} options
 * @param {string[]} options.include
 * @param {string[]} options.exclude
 * @param {CustomElementRegistry} options.registry
 * @returns {Object}
 */
export function registerElements(options = {}) {
    const {
        include = Object.keys(ELEMENTS),
        exclude = [],
        registry = globalThis.customElements,
    } = options;

    if (!registry) {
        throw new Error(
            "Custom Elements API is not available in this environment."
        );
    }

    const registered = {};

    for (const name of include) {
        if (!Object.hasOwn(ELEMENTS, name)) {
            throw new Error(`Unknown Spice element: ${name}`);
        }

        if (exclude.includes(name)) continue;

        registered[name] = registerElement(
            name,
            ELEMENTS[name],
            registry
        );
    }

    return registered;
}


/**
 * Return the available Spice element definitions.
 */
export function getElementDefinitions() {
    return { ...ELEMENTS };
}
