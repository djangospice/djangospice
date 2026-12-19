import { Socket } from "../socket/Socket.js";
import { UI } from "../ui/UI.js";
import { Application } from "./Application.js";


/**
 * Djangospice Bootstrap
 */
export class Bootstrap {

    /**
     * Create application.
     */
    static app(options = {}) {
        return new Application({
            ...options,
        });
    }


    /**
     * Register core application services.
     */
    static boot(app, options = {}) {
        if (!app) {
            throw new TypeError(
                "register requires an Application instance."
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
            // Core services
            for (const [name, [ServiceClass, serviceOptions]] of
                Object.entries(definitions)) {

                if (app.services.has(name)) {
                    continue;
                }

                app.services.register(
                    name,
                    new ServiceClass(serviceOptions)
                );

                registered.push(name);
            }

            // UI functionality
            UI.register(app, ui);

            return app;

        } catch (error) {
            // Roll back core services registered by this operation.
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

}

