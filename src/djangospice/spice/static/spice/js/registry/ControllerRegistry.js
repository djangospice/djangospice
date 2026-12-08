
import { Registry } from "./Registry.js";

export class ControllerRegistry extends Registry {
    constructor() {
        super({
            name: "ControllerRegistry",
            validate: ControllerRegistry.validateController,
        });
    }

    /**
     * Validate a controller definition.
     *
     * A controller can be:
     * 1. A controller class.
     * 2. A factory function returning a controller instance.
     *
     * @param {*} definition
     * @param {string} key
     */
    static validateController(definition, key) {
        if (typeof definition !== "function") {
            throw new TypeError(
                `ControllerRegistry: Controller "${key}" must be a class or factory function.`
            );
        }
    }

    /**
     * Register a controller definition.
     *
     * @param {string} name
     * @param {Function} definition
     * @returns {Function}
     */
    register(name, definition) {
        return super.register(name, definition);
    }

    /**
     * Create a controller instance.
     *
     * The definition receives the target element and
     * application instance.
     *
     * @param {string} name
     * @param {Element} element
     * @param {object} app
     * @returns {*}
     */
    create(name, element, app) {
        const definition = this.require(name);

        const controller = definition(element, app);

        if (
            !controller ||
            typeof controller !== "object"
        ) {
            throw new TypeError(
                `ControllerRegistry: Factory "${name}" must return a controller object.`
            );
        }

        if (typeof controller.initialize !== "function") {
            throw new TypeError(
                `ControllerRegistry: Controller "${name}" must implement initialize().`
            );
        }

        return controller;
    }

    /**
     * Require a registered controller definition.
     *
     * @param {string} name
     * @returns {Function}
     */
    require(name) {
        const definition = this.get(name);

        if (!definition) {
            throw new Error(
                `ControllerRegistry: Controller "${name}" is not registered.`
            );
        }

        return definition;
    }
}
