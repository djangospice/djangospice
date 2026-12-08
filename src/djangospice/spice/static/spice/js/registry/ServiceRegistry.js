
import { Registry } from "./Registry.js";

export class ServiceRegistry extends Registry {
    constructor() {
        super({
            name: "ServiceRegistry",
            validate: ServiceRegistry.validateService,
        });
    }

    /**
     * Validate a service.
     *
     * A service must be an object or a function.
     * Lifecycle methods are optional.
     *
     * @param {*} service
     * @param {string} key
     */
    static validateService(service, key) {
        const valid =
            service !== null &&
            (
                typeof service === "object" ||
                typeof service === "function"
            );

        if (!valid) {
            throw new TypeError(
                `ServiceRegistry: Service "${key}" must be an object or function.`
            );
        }
    }

    /**
     * Retrieve a service.
     *
     * @param {string} name
     * @returns {*}
     */
    get(name) {
        return super.get(name);
    }

    /**
     * Require a service.
     *
     * Unlike get(), this method throws when the service
     * has not been registered.
     *
     * @param {string} name
     * @returns {*}
     */
    require(name) {
        if (!this.has(name)) {
            throw new Error(
                `ServiceRegistry: Required service "${name}" is not registered.`
            );
        }

        return this.get(name);
    }

    /**
     * Initialize all registered services.
     *
     * Services initialize in registration order.
     *
     * @param {object} app
     */
    async initializeAll(app) {
        for (const [name, service] of this.entries()) {
            if (typeof service.initialize !== "function") {
                continue;
            }

            try {
                await service.initialize(app);
            } catch (error) {
                throw new Error(
                    `Failed to initialize service "${name}".`,
                    { cause: error }
                );
            }
        }
    }

    /**
     * Destroy all registered services.
     *
     * Services are destroyed in reverse registration order.
     *
     * @param {object} app
     */
    async destroyAll(app) {
        const services = [...this.entries()].reverse();

        for (const [name, service] of services) {
            if (typeof service.destroy !== "function") {
                continue;
            }

            try {
                await service.destroy(app);
            } catch (error) {
                throw new Error(
                    `Failed to destroy service "${name}".`,
                    { cause: error }
                );
            }
        }
    }
}
