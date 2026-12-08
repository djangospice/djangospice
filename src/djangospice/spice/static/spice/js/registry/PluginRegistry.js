
import { Registry } from "./Registry.js";

export class PluginRegistry extends Registry {
    constructor() {
        super({
            name: "PluginRegistry",
            validate: PluginRegistry.validatePlugin,
        });

        this.installed = new Set();
    }

    /**
     * Validate plugin definition.
     *
     * @param {object} plugin
     * @param {string} key
     */
    static validatePlugin(plugin, key) {
        if (!plugin || typeof plugin !== "object") {
            throw new TypeError(
                `PluginRegistry: Plugin "${key}" must be an object.`
            );
        }

        if (
            typeof plugin.install !== "function"
        ) {
            throw new TypeError(
                `PluginRegistry: Plugin "${key}" must implement install().`
            );
        }

        if (
            plugin.uninstall !== undefined &&
            typeof plugin.uninstall !== "function"
        ) {
            throw new TypeError(
                `PluginRegistry: Plugin "${key}" uninstall must be a function.`
            );
        }

        if (
            plugin.dependencies !== undefined &&
            !Array.isArray(plugin.dependencies)
        ) {
            throw new TypeError(
                `PluginRegistry: Plugin "${key}" dependencies must be an array.`
            );
        }

        if (
            plugin.version !== undefined &&
            typeof plugin.version !== "string"
        ) {
            throw new TypeError(
                `PluginRegistry: Plugin "${key}" version must be a string.`
            );
        }
    }

    /**
     * Register a plugin definition.
     *
     * Registration does not install the plugin.
     *
     * @param {string} name
     * @param {object} plugin
     */
    register(name, plugin) {
        if (plugin.name && plugin.name !== name) {
            throw new Error(
                `PluginRegistry: Plugin name "${plugin.name}" does not match registration key "${name}".`
            );
        }

        return super.register(name, plugin);
    }

    /**
     * Install a registered plugin.
     *
     * @param {string} name
     * @param {object} app
     */
    async install(name, app) {
        const plugin = this.require(name);

        if (this.installed.has(name)) {
            return plugin;
        }

        // Validate dependencies before installation.
        for (const dependency of plugin.dependencies ?? []) {
            if (!this.installed.has(dependency)) {
                throw new Error(
                    `Plugin "${name}" requires plugin "${dependency}" to be installed first.`
                );
            }
        }

        await plugin.install(app);

        this.installed.add(name);

        app.events?.emit("plugin:installed", {
            name,
            version: plugin.version ?? null,
        });

        return plugin;
    }

    /**
     * Uninstall a registered plugin.
     *
     * @param {string} name
     * @param {object} app
     */
    async uninstall(name, app) {
        const plugin = this.require(name);

        if (!this.installed.has(name)) {
            return false;
        }

        // Prevent removal when another installed plugin
        // depends on this plugin.
        const dependents = [];

        for (const [otherName, otherPlugin] of this.entries()) {
            if (
                otherName !== name &&
                this.installed.has(otherName) &&
                (otherPlugin.dependencies ?? []).includes(name)
            ) {
                dependents.push(otherName);
            }
        }

        if (dependents.length > 0) {
            throw new Error(
                `Cannot uninstall "${name}". Required by: ${dependents.join(", ")}.`
            );
        }

        if (typeof plugin.uninstall === "function") {
            await plugin.uninstall(app);
        }

        this.installed.delete(name);

        app.events?.emit("plugin:uninstalled", {
            name,
        });

        return true;
    }

    /**
     * Check whether a plugin is installed.
     *
     * @param {string} name
     */
    isInstalled(name) {
        return this.installed.has(name);
    }

    /**
     * Get installed plugins.
     */
    getInstalled() {
        return [...this.installed].map(name => ({
            name,
            plugin: this.get(name),
        }));
    }

    /**
     * Require a registered plugin.
     */
    require(name) {
        if (!this.has(name)) {
            throw new Error(
                `PluginRegistry: Plugin "${name}" is not registered.`
            );
        }

        return this.get(name);
    }

    /**
     * Uninstall all plugins in reverse installation order.
     */
    async uninstallAll(app) {
        const installed = [...this.installed].reverse();

        for (const name of installed) {
            await this.uninstall(name, app);
        }
    }
}
