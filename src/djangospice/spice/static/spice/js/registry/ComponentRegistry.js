
import { Registry } from "./Registry.js";

export class ComponentRegistry extends Registry {
    constructor() {
        super({
            name: "ComponentRegistry",
            validate: ComponentRegistry.validateComponent,
        });
    }

    /**
     * Validate a component registration.
     *
     * @param {*} component
     */
    static validateComponent(component, key) {
        if (
            !component ||
            typeof component !== "object"
        ) {
            throw new TypeError(
                `ComponentRegistry: Component "${key}" must be an object.`
            );
        }

        const lifecycleMethods = [
            "initialize",
            "mount",
            "unmount",
            "destroy",
        ];

        const hasLifecycleMethod = lifecycleMethods.some(
            method => typeof component[method] === "function"
        );

        if (!hasLifecycleMethod) {
            throw new TypeError(
                `ComponentRegistry: Component "${key}" must implement at least one lifecycle method: ${lifecycleMethods.join(", ")}.`
            );
        }
    }

    /**
     * Register a component.
     *
     * @param {string} name
     * @param {object} component
     * @returns {object}
     */
    register(name, component) {
        return super.register(name, component);
    }

    /**
     * Get a component.
     *
     * @param {string} name
     * @returns {object|undefined}
     */
    get(name) {
        return super.get(name);
    }

    /**
     * Initialize all registered components.
     *
     * Initialization order follows registration order.
     *
     * @param {object} app
     */
    async initializeAll(app) {
        for (const [name, component] of this.entries()) {
            if (typeof component.initialize !== "function") {
                continue;
            }

            try {
                await component.initialize(app);
            } catch (error) {
                throw new Error(
                    `Failed to initialize component "${name}".`,
                    { cause: error }
                );
            }
        }
    }

    /**
     * Mount all registered components into a DOM subtree.
     *
     * @param {Element|Document} root
     * @param {object} app
     */
    async mountAll(root, app) {
        for (const [name, component] of this.entries()) {
            if (typeof component.mount !== "function") {
                continue;
            }

            try {
                await component.mount(root, app);
            } catch (error) {
                throw new Error(
                    `Failed to mount component "${name}".`,
                    { cause: error }
                );
            }
        }
    }

    /**
     * Unmount all registered components from a DOM subtree.
     *
     * Unmount in reverse registration order to release
     * dependent resources safely.
     *
     * @param {Element|Document} root
     * @param {object} app
     */
    async unmountAll(root, app) {
        const components = [...this.entries()].reverse();

        for (const [name, component] of components) {
            if (typeof component.unmount !== "function") {
                continue;
            }

            try {
                await component.unmount(root, app);
            } catch (error) {
                throw new Error(
                    `Failed to unmount component "${name}".`,
                    { cause: error }
                );
            }
        }
    }

    /**
     * Destroy all registered components.
     *
     * @param {object} app
     */
    async destroyAll(app) {
        const components = [...this.entries()].reverse();

        for (const [name, component] of components) {
            if (typeof component.destroy !== "function") {
                continue;
            }

            try {
                await component.destroy(app);
            } catch (error) {
                throw new Error(
                    `Failed to destroy component "${name}".`,
                    { cause: error }
                );
            }
        }
    }
}
