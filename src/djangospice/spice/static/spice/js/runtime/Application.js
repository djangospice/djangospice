
import { ComponentRegistry } from "../registry/ComponentRegistry.js";
import { ServiceRegistry } from "../registry/ServiceRegistry.js";
import { ControllerRegistry } from "../registry/ControllerRegistry.js";
import { IntegrationRegistry } from "../registry/IntegrationRegistry.js";
import { PluginRegistry } from "../registry/PluginRegistry.js";
import { InitializerRegistry } from "../registry/InitializerRegistry.js";

import { EventBus } from "../events/EventBus.js";
import { ApplicationLifecycle } from "../lifecycle/ApplicationLifecycle.js";


/**
 * Application
 *
 * Central frontend runtime.
 *
 * Owns:
 * - Registries
 * - EventBus
 * - Application lifecycle
 * - Startup orchestration
 */
export class Application {

    constructor(options = {}) {
        this.options = {
            name: "SpiceApplication",
            root: globalThis.document ?? null,
            autoMount: true,
            enableSocket:true,
            ...options,
        };

        // Runtime state
        this.state = "created";
        this.started = false;

        // Registries
        this.components = new ComponentRegistry();
        this.services = new ServiceRegistry();
        this.controllers = new ControllerRegistry();
        this.integrations = new IntegrationRegistry();
        this.plugins = new PluginRegistry();
        this.initializers = new InitializerRegistry();

        // Internal event system
        this.events = new EventBus();

        // Lifecycle manager
        this.lifecycle = new ApplicationLifecycle({
            onError: (error, context) => {
                this.handleError(error, context);
            },
        });

        // Initializer cleanup callbacks
        this.initializerCleanups = [];

        // Global lifecycle order
        this.lifecycleRegistries = [
            this.services,
            this.integrations,
            this.components,
        ];
    }

    /* ---------------------------------------------------------
     * Startup
     * --------------------------------------------------------- */

    async start() {
        if (this.state === "progress") {
            return this;
        }

        if (this.state !== "created") {
            throw new Error(
                `${this.options.name}: Cannot start application from state "${this.state}".`
            );
        }

        this.state = "starting";

        try {
            // 1. Initialize global participants.
            await this.lifecycle.initialize(
                this.lifecycleRegistries,
                this
            );

            // 2. Run additional startup tasks.
            this.initializerCleanups =
                await this.initializers.initializeAll(this);

            // 3. Mount initial DOM.
            if (this.options.autoMount && this.options.root) {
                await this.lifecycle.mount(
                    this.options.root,
                    [this.components],
                    this
                );

                this.events.emit("application:mounted", {
                    root: this.options.root,
                });
            }

            this.started = true;
            this.state = "progress";

            this.events.emit("application:ready", {
                application: this,
                name: this.options.name,
            });

            return this;

        } catch (error) {
            await this.rollbackStartup();

            this.state = "failed";
            this.started = false;

            this.handleError(error, {
                phase: "startup",
            });

            throw error;
        }
    }

    /* ---------------------------------------------------------
     * DOM Lifecycle
     * --------------------------------------------------------- */

    async mount(root) {
        this.assertRunning();

        if (!root) {
            throw new TypeError(
                `${this.options.name}: Mount root is required.`
            );
        }

        await this.lifecycle.mount(
            root,
            [this.components],
            this
        );

        this.events.emit("application:mounted", {
            root,
        });

        return this;
    }

    async unmount(root) {
        this.assertRunning();

        if (!root) return this;

        await this.lifecycle.unmount(
            root,
            [this.components],
            this
        );

        this.events.emit("application:unmounted", {
            root,
        });

        return this;
    }

    /* ---------------------------------------------------------
     * Registry Access
     * --------------------------------------------------------- */

    service(name) {
        return this.services.get(name);
    }

    requireService(name) {
        return this.services.require(name);
    }

    component(name) {
        return this.components.get(name);
    }

    controller(name) {
        return this.controllers.get(name);
    }

    integration(name) {
        return this.integrations.get(name);
    }

    plugin(name) {
        return this.plugins.get(name);
    }

    /* ---------------------------------------------------------
     * Initializers
     * --------------------------------------------------------- */

    registerInitializer(name, initializer) {
        if (this.state !== "created") {
            throw new Error(
                "Initializers must be registered before application startup."
            );
        }

        return this.initializers.register(name, initializer);
    }

    async cleanupInitializers(phase) {
        const entries = [...this.initializerCleanups].reverse();

        this.initializerCleanups = [];

        for (const entry of entries) {
            try {
                if (typeof entry.cleanup === "function") {
                    await entry.cleanup();
                }

                if (
                    typeof entry.initializer?.destroy === "function"
                ) {
                    await entry.initializer.destroy(this);
                }

            } catch (error) {
                this.handleError(error, {
                    phase,
                    name: entry.name,
                });
            }
        }
    }

    /* ---------------------------------------------------------
     * Startup Rollback
     * --------------------------------------------------------- */

    async rollbackStartup() {
        await this.cleanupInitializers(
            "initializer-rollback"
        );

        if (!this.lifecycle.destroyed) {
            await this.lifecycle.destroy(this);
        }
    }

    /* ---------------------------------------------------------
     * Shutdown
     * --------------------------------------------------------- */

    async stop() {
        if (this.state === "stopped") return;

        if (this.state !== "progress") {
            throw new Error(
                `${this.options.name}: Cannot stop application from state "${this.state}".`
            );
        }

        this.state = "stopping";

        try {
            this.events.emit("application:before-stop", {
                application: this,
            });

            // 1. Clean up initializers.
            await this.cleanupInitializers(
                "initializer-destroy"
            );

            // 2. Destroy global participants.
            await this.lifecycle.destroy(this);

            this.events.emit("application:stopped", {
                name: this.options.name,
            });

            this.state = "stopped";
            this.started = false;

            this.events.destroy();

        } catch (error) {
            this.state = "failed";
            this.started = false;

            this.handleError(error, {
                phase: "shutdown",
            });

            throw error;
        }
    }

    /* ---------------------------------------------------------
     * Error Handling
     * --------------------------------------------------------- */

    handleError(error, context = {}) {
        if (typeof this.options.onError === "function") {
            try {
                this.options.onError(error, context);
            } catch (handlerError) {
                console.error(
                    `[${this.options.name}] Error handler failed:`,
                    handlerError
                );
            }

            return;
        }

        console.error(
            `[${this.options.name}]`,
            context,
            error
        );
    }

    /* ---------------------------------------------------------
     * State
     * --------------------------------------------------------- */

    assertRunning() {
        if (this.state !== "progress") {
            throw new Error(
                `${this.options.name}: Application is not progress.`
            );
        }
    }

    get isRunning() {
        return this.state === "progress";
    }

    get isDestroyed() {
        return this.state === "stopped";
    }
}
