
/**
 * ApplicationLifecycle
 *
 * Coordinates the lifecycle of application components,
 * services and integrations.
 *
 * Responsibilities:
 * - Global initialization
 * - DOM mounting
 * - DOM unmounting
 * - Cleanup management
 * - Reverse-order destruction
 * - Initialization rollback
 */
export class ApplicationLifecycle {

    constructor({ onError = null } = {}) {
        this.initialized = false;
        this.destroyed = false;
        this.busy = false;

        this.participants = [];
        this.cleanups = [];

        this.onError = onError;
    }

    /* ---------------------------------------------------------
     * Initialization
     * --------------------------------------------------------- */

    async initialize(registries, app) {
        this.assertActive();

        if (this.initialized) return;

        this.assertNotBusy();

        this.busy = true;

        try {
            for (const registry of registries) {
                for (const [name, participant] of registry.entries()) {
                    if (typeof participant.initialize !== "function") {
                        continue;
                    }

                    let cleanup;

                    try {
                        cleanup = await participant.initialize(app);
                    } catch (error) {
                        throw this.createError(
                            `Failed to initialize "${name}".`,
                            error,
                            { name, phase: "initialize" }
                        );
                    }

                    this.participants.push({
                        name,
                        participant,
                        registry,
                    });

                    if (typeof cleanup === "function") {
                        this.cleanups.push({
                            name,
                            cleanup,
                        });
                    }
                }
            }

            this.initialized = true;

        } catch (error) {
            await this.rollback(app);
            throw error;

        } finally {
            this.busy = false;
        }
    }

    /* ---------------------------------------------------------
     * DOM Mounting
     * --------------------------------------------------------- */

    async mount(root, registries, app) {
        this.assertInitialized();

        if (!root) {
            throw new TypeError(
                "ApplicationLifecycle: Mount root is required."
            );
        }

        for (const registry of registries) {
            for (const [name, participant] of registry.entries()) {
                if (typeof participant.mount !== "function") {
                    continue;
                }

                try {
                    const result = participant.mount(root, app);

                    const cleanup = this.isPromise(result)
                        ? await result
                        : result;

                    if (typeof cleanup === "function") {
                        this.cleanups.push({
                            name,
                            cleanup,
                            root,
                        });
                    }

                } catch (error) {
                    throw this.createError(
                        `Failed to mount "${name}".`,
                        error,
                        { name, phase: "mount" }
                    );
                }
            }
        }
    }

    /* ---------------------------------------------------------
     * DOM Unmounting
     * --------------------------------------------------------- */

    async unmount(root, registries, app) {
        this.assertInitialized();

        if (!root) return;

        const participants = [];

        for (const registry of registries) {
            participants.push(...registry.entries());
        }

        // Unmount in reverse registration order.
        for (const [name, participant] of participants.reverse()) {
            if (typeof participant.unmount !== "function") {
                continue;
            }

            try {
                const result = participant.unmount(root, app);

                if (this.isPromise(result)) {
                    await result;
                }

            } catch (error) {
                this.reportError(error, {
                    name,
                    phase: "unmount",
                    root,
                });
            }
        }

        await this.runMountCleanups(root);
    }

    /* ---------------------------------------------------------
     * Mount Cleanup
     * --------------------------------------------------------- */

    async runMountCleanups(root) {
        const remaining = [];

        for (const entry of [...this.cleanups].reverse()) {
            // Global initialization cleanup is retained.
            if (!entry.root) {
                remaining.push(entry);
                continue;
            }

            const belongsToRoot =
                entry.root === root ||
                root.contains?.(entry.root);

            if (!belongsToRoot) {
                remaining.push(entry);
                continue;
            }

            try {
                const result = entry.cleanup();

                if (this.isPromise(result)) {
                    await result;
                }

            } catch (error) {
                this.reportError(error, {
                    name: entry.name,
                    phase: "mount-cleanup",
                    root,
                });
            }
        }

        this.cleanups = remaining.reverse();
    }

    /* ---------------------------------------------------------
     * Global Cleanup
     * --------------------------------------------------------- */

    async runCleanups() {
        const cleanups = this.cleanups.splice(0).reverse();

        for (const entry of cleanups) {
            try {
                const result = entry.cleanup();

                if (this.isPromise(result)) {
                    await result;
                }

            } catch (error) {
                this.reportError(error, {
                    name: entry.name,
                    phase: "cleanup",
                });
            }
        }
    }

    /* ---------------------------------------------------------
     * Rollback
     * --------------------------------------------------------- */

    async rollback(app) {
        await this.runCleanups();

        const participants = [...this.participants].reverse();

        for (const entry of participants) {
            if (typeof entry.participant.destroy !== "function") {
                continue;
            }

            try {
                const result = entry.participant.destroy(app);

                if (this.isPromise(result)) {
                    await result;
                }

            } catch (error) {
                this.reportError(error, {
                    name: entry.name,
                    phase: "rollback",
                });
            }
        }

        this.participants = [];
        this.initialized = false;
    }

    /* ---------------------------------------------------------
     * Destruction
     * --------------------------------------------------------- */

    async destroy(app) {
        if (this.destroyed) return;

        this.assertNotBusy();

        this.busy = true;

        try {
            await this.runCleanups();

            const participants = [...this.participants].reverse();

            for (const entry of participants) {
                if (typeof entry.participant.destroy !== "function") {
                    continue;
                }

                try {
                    const result = entry.participant.destroy(app);

                    if (this.isPromise(result)) {
                        await result;
                    }

                } catch (error) {
                    this.reportError(error, {
                        name: entry.name,
                        phase: "destroy",
                    });
                }
            }

            this.participants = [];
            this.initialized = false;
            this.destroyed = true;

        } finally {
            this.busy = false;
        }
    }

    /* ---------------------------------------------------------
     * Utilities
     * --------------------------------------------------------- */

    isPromise(value) {
        return value !== null &&
            value !== undefined &&
            typeof value.then === "function";
    }

    createError(message, cause, context = {}) {
        const error = new Error(message, { cause });

        error.context = context;

        return error;
    }

    reportError(error, context = {}) {
        if (typeof this.onError === "function") {
            try {
                this.onError(error, context);
            } catch (handlerError) {
                console.error(
                    "[ApplicationLifecycle] Error handler failed:",
                    handlerError
                );
            }

            return;
        }

        console.error(
            "[ApplicationLifecycle]",
            context,
            error
        );
    }

    assertActive() {
        if (this.destroyed) {
            throw new Error(
                "ApplicationLifecycle has been destroyed."
            );
        }
    }

    assertInitialized() {
        this.assertActive();

        if (!this.initialized) {
            throw new Error(
                "ApplicationLifecycle has not been initialized."
            );
        }

        this.assertNotBusy();
    }

    assertNotBusy() {
        if (this.busy) {
            throw new Error(
                "ApplicationLifecycle: Another global lifecycle operation is in progress."
            );
        }
    }
}
