
/* ============================================================
 * Application runtime
 * ============================================================ */

import { Application } from "./Application.js";
import { bootstrapApplication} from "./Bootstrap.js";



/* ============================================================
 * Core services
 * ============================================================ */

import { Socket } from "../realtime/Socket.js";


/* ============================================================
 * UI registration
 * ============================================================ */

import { registerUI } from "../ui/register.js";


/* ============================================================
 * Core registration
 * ============================================================ */

/**
 * Register built-in functionality.
 *
 * @param {Application} app
 * @param {Object} options
 * @returns {Application}
 */
export function registerServices(app, options = {}) {
    if (!app) {
        throw new TypeError(
            "registerServices requires an Application instance."
        );
    }

    const {
        services = {},
        ui = {},
    } = options;

    const definitions = {
        socket: [Socket, services.socket ?? {}],
    };

    const registered = [];

    try {
        for (const [name, [ServiceClass, serviceOptions]] of
            Object.entries(definitions)) {

            if (app.services.has(name)) continue;

            app.services.register(
                name,
                new ServiceClass(serviceOptions)
            );

            registered.push(name);
        }

        registerUI(app, ui);

        return app;

    } catch (error) {
        for (const name of registered.reverse()) {
            try {
                app.services.unregister(name);
            } catch (rollbackError) {
                app.handleError?.(rollbackError, {
                    phase: "core-registration-rollback",
                    service: name,
                });
            }
        }

        throw error;
    }
}


/* ============================================================
 * Application startup
 * ============================================================ */

/**
 * Create, configure and start the Djangospice runtime.
 *
 * @param {Object} options
 * @returns {Promise<Application>}
 */
export async function startApplication(options = {}) {
    const {
        application = {},
        services = {},
        ui = {},
        configure = null,
    } = options;

    if (
        configure !== null &&
        typeof configure !== "function"
    ) {
        throw new TypeError(
            "configure must be a function or null."
        );
    }

    return bootstrapApplication({
        options: application,

        async configure(app) {
            registerServices(app, {
                services,
                ui,
            });

            if (configure) {
                await configure(app);
            }
        },
    });
}
