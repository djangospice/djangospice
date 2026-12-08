
import { Registry } from "./Registry.js";

export class InitializerRegistry extends Registry {
    constructor() {
        super({
            name: "InitializerRegistry",
            validate: InitializerRegistry.validateInitializer,
        });
    }

    /**
     * Validate initializer definition.
     */
    static validateInitializer(initializer, key) {
        if (
            !initializer ||
            typeof initializer !== "object"
        ) {
            throw new TypeError(
                `InitializerRegistry: Initializer "${key}" must be an object.`
            );
        }

        if (typeof initializer.initialize !== "function") {
            throw new TypeError(
                `InitializerRegistry: "${key}" must implement initialize(app).`
            );
        }

        if (
            initializer.priority !== undefined &&
            !Number.isFinite(initializer.priority)
        ) {
            throw new TypeError(
                `InitializerRegistry: "${key}" priority must be a finite number.`
            );
        }

        if (
            initializer.dependsOn !== undefined &&
            !Array.isArray(initializer.dependsOn)
        ) {
            throw new TypeError(
                `InitializerRegistry: "${key}" dependsOn must be an array.`
            );
        }
    }

    /**
     * Register an initializer.
     *
     * @param {string} name
     * @param {object} initializer
     */
    register(name, initializer) {
        const normalized = {
            priority: 100,
            dependsOn: [],
            ...initializer,
        };

        return super.register(name, normalized);
    }

    /**
     * Resolve initialization order.
     *
     * Uses topological sorting with priority ordering.
     *
     * @returns {Array<[string, object]>}
     */
    resolveOrder() {
        const entries = [...this.entries()];

        const nodes = new Map(entries);

        const resolved = [];
        const visiting = new Set();
        const visited = new Set();

        const visit = (name, chain = []) => {
            if (visited.has(name)) {
                return;
            }

            if (visiting.has(name)) {
                throw new Error(
                    `InitializerRegistry: Circular dependency detected: ${[
                        ...chain,
                        name,
                    ].join(" -> ")}`
                );
            }

            const initializer = nodes.get(name);

            if (!initializer) {
                throw new Error(
                    `InitializerRegistry: Dependency "${name}" is not registered.`
                );
            }

            visiting.add(name);

            for (const dependency of initializer.dependsOn) {
                visit(dependency, [...chain, name]);
            }

            visiting.delete(name);
            visited.add(name);

            resolved.push([name, initializer]);
        };

        // Priority establishes the initial traversal order.
        const ordered = entries.sort(
            (a, b) => a[1].priority - b[1].priority
        );

        for (const [name] of ordered) {
            visit(name);
        }

        return resolved;
    }

    /**
     * Initialize all registered initializers.
     *
     * @param {object} app
     * @returns {Promise<Array>}
     */
    async initializeAll(app) {
        const ordered = this.resolveOrder();
        const completed = [];

        try {
            for (const [name, initializer] of ordered) {
                const cleanup = await initializer.initialize(app);

                completed.push({
                    name,
                    initializer,
                    cleanup:
                        typeof cleanup === "function"
                            ? cleanup
                            : null,
                });
            }

            return completed;
        } catch (error) {
            // Roll back successfully initialized initializers.
            for (const entry of completed.reverse()) {
                if (entry.cleanup) {
                    try {
                        await entry.cleanup();
                    } catch (cleanupError) {
                        console.error(
                            `[InitializerRegistry] Cleanup failed for "${entry.name}":`,
                            cleanupError
                        );
                    }
                }

                if (
                    typeof entry.initializer.destroy === "function"
                ) {
                    try {
                        await entry.initializer.destroy(app);
                    } catch (destroyError) {
                        console.error(
                            `[InitializerRegistry] Destruction failed for "${entry.name}":`,
                            destroyError
                        );
                    }
                }
            }

            throw error;
        }
    }
}
