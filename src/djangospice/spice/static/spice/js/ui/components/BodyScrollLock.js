
/**
 * Shared document body scroll lock.
 *
 * Multiple UI features can acquire a lock independently. The original body
 * overflow style is restored only after every owner releases its lock.
 *
 * Usage:
 *   bodyScrollLock.acquire(this);
 *   bodyScrollLock.release(this);
 */

export class BodyScrollLock {
    constructor() {
        this.documents = new WeakMap();
    }

    /**
     * Acquire a scroll lock for an owner.
     *
     * Repeated acquisition by the same owner is idempotent.
     *
     * @param {object|string|symbol} owner
     * @param {Document} doc
     * @returns {boolean}
     */
    acquire(owner, doc = this.getDefaultDocument()) {
        if (owner == null) {
            throw new TypeError("BodyScrollLock requires a lock owner.");
        }

        if (!doc?.body) {
            return false;
        }

        let state = this.documents.get(doc);

        if (!state) {
            state = {
                body: doc.body,
                originalOverflow: doc.body.style.overflow,
                owners: new Set(),
            };

            this.documents.set(doc, state);
        }

        if (state.owners.has(owner)) {
            return true;
        }

        state.owners.add(owner);
        state.body.style.overflow = "hidden";

        return true;
    }

    /**
     * Release the scroll lock belonging to an owner.
     *
     * @param {object|string|symbol} owner
     * @param {Document} doc
     * @returns {boolean}
     */
    release(owner, doc = this.getDefaultDocument()) {
        if (owner == null || !doc) {
            return false;
        }

        const state = this.documents.get(doc);

        if (!state || !state.owners.has(owner)) {
            return false;
        }

        state.owners.delete(owner);

        if (state.owners.size === 0) {
            state.body.style.overflow = state.originalOverflow;
            this.documents.delete(doc);
        }

        return true;
    }

    /**
     * Check whether a document currently has an active scroll lock.
     *
     * @param {Document} doc
     * @returns {boolean}
     */
    isLocked(doc = this.getDefaultDocument()) {
        if (!doc) {
            return false;
        }

        const state = this.documents.get(doc);

        return Boolean(state?.owners.size);
    }

    /**
     * Check whether a particular owner holds a lock.
     *
     * @param {object|string|symbol} owner
     * @param {Document} doc
     * @returns {boolean}
     */
    hasLock(owner, doc = this.getDefaultDocument()) {
        if (owner == null || !doc) {
            return false;
        }

        return this.documents.get(doc)?.owners.has(owner) ?? false;
    }

    getDefaultDocument() {
        return typeof document !== "undefined" ? document : null;
    }
}

export const bodyScrollLock = new BodyScrollLock();

export default bodyScrollLock;
