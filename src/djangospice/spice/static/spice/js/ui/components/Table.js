const TABLE_ROW_SELECTOR = '[data-table-row]';
const TABLE_ROW_CHECKBOX_SELECTOR = '[data-row-checkbox]';
const TABLE_ENABLED_ROW_CHECKBOX_SELECTOR = '[data-row-checkbox]:not(:disabled)';

const TABLE_ACTION_SELECTOR = '[data-action]';
const TABLE_TOGGLE_ALL_SELECTOR = '[data-action="toggle-all"]';

const TABLE_CONTEXT_MENU_SELECTOR = '[data-context-menu]';
const TABLE_BULK_ACTIONS_SELECTOR = '[data-bulk-actions]';
const TABLE_SELECTED_COUNT_SELECTOR = '[data-selected-count]';
const TABLE_HIDDEN_INPUTS_SELECTOR = '[data-hidden-inputs]';
const TABLE_DROPDOWN_SELECTOR = '[data-dropdown]';

const TABLE_INTERACTIVE_SELECTOR = [
    'a',
    'button',
    'input',
    'select',
    'textarea',
    'label',
    '[data-no-row-select]',
    '[contenteditable="true"]',
    '[role="button"]',
    '[role="menuitem"]'
].join(', ');

const TABLE_CONTEXT_MENU_TARGET_ATTRIBUTES = [
    'hx-get',
    'hx-post',
    'hx-delete',
    'hx-patch',
    'hx-put',
    'href',
];

const TABLE_SELECTED_CLASS = 'is-selected';
const TABLE_HIDDEN_CLASS = 'hidden';

const TABLE_CONTEXT_MENU_WIDTH = 224;
const TABLE_CONTEXT_MENU_HEIGHT = 260;
const TABLE_CONTEXT_MENU_OFFSET = 8;

/**
 * Table
 *
 * Handles:
 * - Row selection and highlighting
 * - Bulk action state synchronization
 * - Select-all and indeterminate checkbox states
 * - Dynamic [id] context menu bindings
 * - HTMX table replacement compatibility
 */

export class Table {

    constructor() {
        this.app = null;
        this.el = null;

        this.selected = new Set();

        this.contextMenu = {
            x: 0,
            y: 0,
            recordId: null,
        };

        this.initialized = false;
    }

    // ---------------------------------------------------------
    // LIFECYCLE
    // ---------------------------------------------------------

    /**
     * Initialize the service.
     */
    initialize(app) {
        this.app = app ?? null;

        return this;
    }

    /**
     * Mount the table controller.
     */
    mount(root, app = this.app) {
        if (app) {
            this.app = app;
        }

        this.el = root;

        if (!this.el || this.initialized) {
            return this;
        }

        this.el.addEventListener('click', this.handleClick);
        this.el.addEventListener('contextmenu', this.handleContextMenu);
        this.el.addEventListener('change', this.handleChange);

        window.addEventListener('keydown', this.handleKeydown);

        window.addEventListener('scroll', this.handleScroll, {
            passive: true,
        });

        this.syncState();

        this.initialized = true;

        return this;
    }

    /**
     * Unmount the table controller.
     */
    unmount(root = this.el) {
        if (!this.initialized || (root && root !== this.el)) {
            return this;
        }

        this.el?.removeEventListener('click', this.handleClick);
        this.el?.removeEventListener('contextmenu', this.handleContextMenu);
        this.el?.removeEventListener('change', this.handleChange);

        window.removeEventListener('keydown', this.handleKeydown);
        window.removeEventListener('scroll', this.handleScroll);

        this.closeContextMenu();

        this.el = null;
        this.selected.clear();
        this.initialized = false;

        return this;
    }

    /**
     * Destroy the service.
     */
    destroy(app = this.app) {
        this.unmount();

        this.app = null;

        return this;
    }

    // ---------------------------------------------------------
    // CLICK DELEGATION
    // ---------------------------------------------------------

    /**
     * Handle table clicks.
     */
    handleClick = (e) => {

        // Close context menu on outside click.
        if (!e.target.closest(TABLE_CONTEXT_MENU_SELECTOR)) {
            this.closeContextMenu();
        }

        // Handle explicit table actions.
        const actionEl = e.target.closest(TABLE_ACTION_SELECTOR);

        if (actionEl && this.el.contains(actionEl)) {
            const action = actionEl.dataset.action;

            if (action === 'clear-selection') {
                this.clearSelection();
            }
        }

        // ROW CLICK: NAVIGATION OR SELECTION

        const row = e.target.closest(TABLE_ROW_SELECTOR);

        if (!row || !this.el.contains(row)) return;

        // Ignore clicks on interactive elements.
        if (e.target.closest(TABLE_INTERACTIVE_SELECTOR)) {
            return;
        }

        // Respect explicit navigation.
        if (row.dataset.navigation === 'true') {
            return;
        }

        // Otherwise, perform row selection.
        const checkbox = row.querySelector(TABLE_ROW_CHECKBOX_SELECTOR);

        if (!checkbox || checkbox.disabled) return;

        checkbox.checked = !checkbox.checked;

        checkbox.dispatchEvent(
            new Event('change', { bubbles: true })
        );
    };

    // ---------------------------------------------------------
    // CONTEXT MENU
    // ---------------------------------------------------------

    /**
     * Handle context menu interactions.
     */
    handleContextMenu = (e) => {
        const row = e.target.closest(TABLE_ROW_SELECTOR);

        if (row && this.el.contains(row)) {
            e.preventDefault();

            const recordId = row.dataset.objectId;

            this.openContextMenu(e, recordId);
        }
    };

    /**
     * Handle keyboard interactions.
     */
    handleKeydown = (e) => {
        if (e.key === 'Escape') {
            this.closeContextMenu();
        }
    };

    /**
     * Close context menu when scrolling.
     */
    handleScroll = () => {
        this.closeContextMenu();
    };

    /**
     * Open context menu for a record.
     */
    openContextMenu(event, id) {
        this.contextMenu.recordId = id;

        this.contextMenu.x = Math.max(
            TABLE_CONTEXT_MENU_OFFSET,
            Math.min(
                event.clientX,
                window.innerWidth -
                    TABLE_CONTEXT_MENU_WIDTH -
                    TABLE_CONTEXT_MENU_OFFSET
            )
        );

        this.contextMenu.y = Math.max(
            TABLE_CONTEXT_MENU_OFFSET,
            Math.min(
                event.clientY,
                window.innerHeight -
                    TABLE_CONTEXT_MENU_HEIGHT -
                    TABLE_CONTEXT_MENU_OFFSET
            )
        );

        const menuEl = this.el.querySelector(TABLE_CONTEXT_MENU_SELECTOR);

        if (menuEl) {
            menuEl.dataset.activeRecordId = id;

            menuEl.style.left = `${this.contextMenu.x}px`;
            menuEl.style.top = `${this.contextMenu.y}px`;

            menuEl.classList.remove(TABLE_HIDDEN_CLASS);

            menuEl.querySelectorAll('a, button').forEach(el => {

                TABLE_CONTEXT_MENU_TARGET_ATTRIBUTES.forEach(attr => {

                    if (el.hasAttribute(attr)) {

                        const originalAttrKey =
                            `data-original-${attr.replace('-', '')}`;

                        if (!el.hasAttribute(originalAttrKey)) {
                            el.setAttribute(
                                originalAttrKey,
                                el.getAttribute(attr)
                            );
                        }

                        const template = el.getAttribute(originalAttrKey);

                        const resolvedUrl = template.replaceAll('[id]', id);

                        el.setAttribute(attr, resolvedUrl);
                    }
                });

                if (window.htmx) {
                    htmx.process(el);
                }
            });
        }
    }

    /**
     * Close context menu.
     */
    closeContextMenu() {
        const menuEl = this.el?.querySelector(
            TABLE_CONTEXT_MENU_SELECTOR
        );

        if (menuEl) {
            menuEl.classList.add(TABLE_HIDDEN_CLASS);
        }
    }

    // ---------------------------------------------------------
    // SELECTION
    // ---------------------------------------------------------

    /**
     * Handle selection changes.
     */
    handleChange = (e) => {

        const actionEl = e.target.closest(TABLE_ACTION_SELECTOR);

        if (!actionEl) return;

        const action = actionEl.dataset.action;

        if (action === 'toggle-all') {
            this.toggleAll(actionEl.checked);

        } else if (action === 'toggle-row') {
            this.toggleRow(actionEl.value, actionEl.checked);
        }
    };

    /**
     * Toggle all selectable rows.
     */
    toggleAll(checked) {
        const checkboxes = this.el.querySelectorAll(
            TABLE_ENABLED_ROW_CHECKBOX_SELECTOR
        );

        checkboxes.forEach(cb => {

            cb.checked = checked;

            if (checked) {
                this.selected.add(cb.value);
            } else {
                this.selected.delete(cb.value);
            }

            this.syncRow(cb);
        });

        this.syncHeaderCheckbox();
        this.syncState();
    }

    /**
     * Toggle individual row selection.
     */
    toggleRow(id, checked) {

        if (checked) {
            this.selected.add(id);
        } else {
            this.selected.delete(id);
        }

        const checkbox = Array.from(
            this.el.querySelectorAll(TABLE_ROW_CHECKBOX_SELECTOR)
        ).find(cb => cb.value === id);

        if (checkbox) {
            this.syncRow(checkbox);
        }

        this.syncHeaderCheckbox();
        this.syncState();
    }

    /**
     * Synchronize checkbox state with row highlighting.
     */
    syncRow(checkbox) {
        const row = checkbox.closest(TABLE_ROW_SELECTOR);

        if (!row) return;

        row.classList.toggle(TABLE_SELECTED_CLASS, checkbox.checked);
    }

    /**
     * Synchronize header checkbox states.
     */
    syncHeaderCheckbox() {
        const selectAll = this.el.querySelector(TABLE_TOGGLE_ALL_SELECTOR);

        if (!selectAll) return;

        const checkboxes = Array.from(
            this.el.querySelectorAll(TABLE_ENABLED_ROW_CHECKBOX_SELECTOR)
        );

        const selectedCount = checkboxes.filter(
            cb => cb.checked
        ).length;

        selectAll.checked =
            checkboxes.length > 0 &&
            selectedCount === checkboxes.length;

        selectAll.indeterminate =
            selectedCount > 0 &&
            selectedCount < checkboxes.length;
    }

    /**
     * Clear all selected rows.
     */
    clearSelection() {
        this.selected.clear();

        this.el.querySelectorAll(TABLE_ROW_CHECKBOX_SELECTOR).forEach(cb => {
            cb.checked = false;
            this.syncRow(cb);
        });

        const selectAll = this.el.querySelector(TABLE_TOGGLE_ALL_SELECTOR);

        if (selectAll) {
            selectAll.checked = false;
            selectAll.indeterminate = false;
        }

        this.syncState();
    }

    // ---------------------------------------------------------
    // BULK ACTION STATE
    // ---------------------------------------------------------

    /**
     * Synchronize bulk action state.
     */
    syncState() {
        const count = this.selected.size;

        const countEl = this.el.querySelector(
            TABLE_SELECTED_COUNT_SELECTOR
        );

        if (countEl) {
            countEl.textContent = count;
        }

        const bulkBar = this.el.querySelector(
            TABLE_BULK_ACTIONS_SELECTOR
        );

        if (bulkBar) {
            bulkBar.classList.toggle(TABLE_HIDDEN_CLASS, count === 0);

            if (count === 0) {
                const bulkDropdown = bulkBar.querySelector(
                    TABLE_DROPDOWN_SELECTOR
                );

                if (
                    bulkDropdown &&
                    !bulkDropdown.classList.contains(TABLE_HIDDEN_CLASS)
                ) {
                    bulkDropdown.classList.add(TABLE_HIDDEN_CLASS);
                }
            }
        }

        const container = this.el.querySelector(
            TABLE_HIDDEN_INPUTS_SELECTOR
        );

        if (container) {
            container.innerHTML = '';

            this.selected.forEach(id => {
                const input = document.createElement('input');

                input.type = 'hidden';
                input.name =
                    container.dataset.paramName || 'selected_objects';
                input.value = id;

                container.appendChild(input);
            });
        }

        this.syncHeaderCheckbox();
    }
}
