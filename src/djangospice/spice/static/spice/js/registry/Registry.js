
/**
 * Base Registry
 *
 * Provides common registration and lookup functionality
 * for the application's specialized registries.
 */
export class Registry {
    constructor({
        name = "Registry",
        validate = null,
    } = {}) {
        this.name = name;
        this.validate = validate;
        this.items = new Map();
    }

    /**
     * Register an item.
     *
     * @param {string} key
     * @param {*} value
     * @returns {*} Registered value
     */
    register(key, value) {
        this.validateKey(key);

        if (this.items.has(key)) {
            throw new Error(
                `${this.name}: "${key}" is already registered.`
            );
        }

        this.validateValue(key, value);

        this.items.set(key, value);

        return value;
    }

    /**
     * Replace an existing registration.
     *
     * @param {string} key
     * @param {*} value
     * @returns {*} Registered value
     */
    replace(key, value) {
        this.validateKey(key);
        this.validateValue(key, value);

        this.items.set(key, value);

        return value;
    }

    /**
     * Unregister an item.
     *
     * @param {string} key
     * @returns {boolean}
     */
    unregister(key) {
        return this.items.delete(key);
    }

    /**
     * Retrieve an item.
     *
     * @param {string} key
     * @returns {*|undefined}
     */
    get(key) {
        return this.items.get(key);
    }

    /**
     * Check whether an item exists.
     *
     * @param {string} key
     * @returns {boolean}
     */
    has(key) {
        return this.items.has(key);
    }

    /**
     * Get all registered keys.
     *
     * @returns {IterableIterator<string>}
     */
    keys() {
        return this.items.keys();
    }

    /**
     * Get all registered values.
     *
     * @returns {IterableIterator<*>}
     */
    values() {
        return this.items.values();
    }

    /**
     * Get all registrations.
     *
     * @returns {IterableIterator<[string, *]>}
     */
    entries() {
        return this.items.entries();
    }

    /**
     * Remove all registrations.
     */
    clear() {
        this.items.clear();
    }

    /**
     * Number of registered items.
     */
    get size() {
        return this.items.size;
    }

    /**
     * Validate registration key.
     *
     * @param {string} key
     */
    validateKey(key) {
        if (typeof key !== "string" || !key.trim()) {
            throw new TypeError(
                `${this.name}: Registration key must be a non-empty string.`
            );
        }
    }

    /**
     * Validate registration value.
     *
     * @param {string} key
     * @param {*} value
     */
    validateValue(key, value) {
        if (typeof this.validate === "function") {
            this.validate(value, key);
        }
    }

    /**
     * Allow iteration over registrations.
     */
    [Symbol.iterator]() {
        return this.items[Symbol.iterator]();
    }
}
