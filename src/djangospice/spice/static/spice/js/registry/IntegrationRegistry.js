
import { Registry } from "./Registry.js";

export class IntegrationRegistry extends Registry {
    constructor() {
        super({
            name: "IntegrationRegistry",
            validate: IntegrationRegistry.validateIntegration,
        });
    }

    /**
     * Validate an integration.
     *
     * @param {*} integration
     * @param {string} key
     */
    static validateIntegration(integration, key) {
        if (
            !integration ||
            typeof integration !== "object"
        ) {
            throw new TypeError(
                `IntegrationRegistry: Integration "${key}" must be an object.`
            );
        }

        const hasLifecycle =
            typeof integration.initialize === "function" ||
            typeof integration.destroy === "function";

        if (!hasLifecycle) {
            throw new TypeError(
                `IntegrationRegistry: Integration "${key}" must implement initialize() or destroy().`
            );
        }
    }

    /**
     * Initialize all integrations.
     *
     * @param {object} app
     */
    async initializeAll(app) {
        for (const [name, integration] of this.entries()) {
            if (typeof integration.initialize !== "function") {
                continue;
            }

            try {
                await integration.initialize(app);
            } catch (error) {
                throw new Error(
                    `Failed to initialize integration "${name}".`,
                    { cause: error }
                );
            }
        }
    }

    /**
     * Destroy all integrations in reverse order.
     *
     * @param {object} app
     */
    async destroyAll(app) {
        const integrations = [...this.entries()].reverse();

        for (const [name, integration] of integrations) {
            if (typeof integration.destroy !== "function") {
                continue;
            }

            try {
                await integration.destroy(app);
            } catch (error) {
                throw new Error(
                    `Failed to destroy integration "${name}".`,
                    { cause: error }
                );
            }
        }
    }
}
