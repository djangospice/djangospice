
import { Application } from "./Application.js";

/**
 * Creates an application instance without starting it.
 *
 * Use this when application setup and startup need to be
 * controlled separately.
 */
export function createApplication(options = {}) {
    return new Application(options);
}

/**
 * Configures and starts an application.
 *
 * The configure callback is responsible for registering
 * application-specific services, components, integrations,
 * controllers, plugins and initializers.
 *
 * @param {Object} options
 * @param {Object} options.options Application constructor options
 * @param {Function} options.configure Application configuration callback
 * @returns {Promise<Application>}
 */
export async function bootstrapApplication({options = {}, configure = null} = {}) {
    const app = createApplication(options);

    if (configure !== null && typeof configure !== "function") {
        throw new TypeError(
            "configure must be a function or null."
        );
    }

    // Register application resources before startup.
    if (configure) {
        try {
            await configure(app);
        } catch (error) {
            app.handleError(error, {
                phase: "configuration"
            });

            throw error;
        }
    }

    // Initialize the application and optionally mount its root.
    await app.start();

    return app;
}
