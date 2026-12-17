
import { LiveDirectives } from "./Directives.js";

export class LiveComponent {
    constructor(element, runtime) {
        this.element = element;
        this.runtime = runtime;

        this.id = element.dataset.liveId;
        this.name = element.dataset.liveComponent;
        this.url = element.dataset.liveUrl || runtime.endpoint;
        this.snapshot = element.dataset.liveSnapshot;

        this.state = {};
        this.pendingUpdates = {};
        this.debounceTimers = new Map();

        this.busy = false;
        this.destroyed = false;

        this.requestQueue = Promise.resolve();

        this.initialValues = new WeakMap();
        this.loadingAttributes = new WeakMap();
        this.loadingHidden = new WeakMap();
    }

    initialize() {
        if (this.destroyed || !this.element) {
            return this;
        }

        this.captureInitialState();

        this.runtime.register(this);

        this.element.dataset.liveInitialized = "true";

        return this;
    }

    getElements(root = this.element, selector = "*") {
        const elements = [];

        if (root.matches?.(selector)) {
            elements.push(root);
        }

        elements.push(
            ...(root.querySelectorAll?.(selector) || [])
        );

        return elements;
    }

    belongsToComponent(element) {
        return (
            this.runtime.getComponentRoot(element) === this.element
        );
    }

    getModelInputs() {
        return this.getElements(this.element, "*").filter(element =>
            this.belongsToComponent(element) &&
            this.runtime.getModelDirective(element)
        );
    }

    captureInitialState(root = this.element) {
        if (this.destroyed) {
            return;
        }

        const inputs = this.getElements(root, "*");

        for (const input of inputs) {
            if (!this.belongsToComponent(input)) {
                continue;
            }

            const model = this.runtime.getModelDirective(input);

            if (!model) {
                continue;
            }

            const value = this.readInput(input);

            if (!(model.field in this.state)) {
                this.state[model.field] = value;
            }

            this.initialValues.set(input, {
                value: input.value,
                checked: input.checked,

                selectedOptions: input.tagName === "SELECT"
                    ? Array.from(input.options)
                        .map((option, index) =>
                            option.selected ? index : -1
                        )
                        .filter(index => index !== -1)
                    : [],

                modelValue: value,
            });
        }
    }

    capturePreservedInputs() {
        const preserved = new Map();
        const occurrences = new Map();

        const inputs = this.getElements(
            this.element,
            "input, textarea, select"
        );

        for (const input of inputs) {
            if (
                !this.belongsToComponent(input) ||
                !LiveDirectives.has(input, "live:input")
            ) {
                continue;
            }

            const identity = this.getInputIdentity(input);

            const index = occurrences.get(identity) || 0;

            occurrences.set(identity, index + 1);

            const key = `${identity}:${index}`;

            preserved.set(key, {
                value: input.type === "file"
                    ? null
                    : input.value,

                checked: input.checked,

                selectedOptions: input.tagName === "SELECT"
                    ? Array.from(input.options)
                        .map((option, optionIndex) =>
                            option.selected ? optionIndex : -1
                        )
                        .filter(optionIndex => optionIndex !== -1)
                    : [],

                focused: document.activeElement === input,

                selectionStart: this.getSelectionPosition(
                    input,
                    "selectionStart"
                ),

                selectionEnd: this.getSelectionPosition(
                    input,
                    "selectionEnd"
                ),
            });
        }

        return preserved;
    }

    getInputIdentity(input) {
        return input.id ||
            `${input.tagName}:${input.name}:${input.type || ""}`;
    }

    getSelectionPosition(input, property) {
        try {
            return typeof input[property] === "number"
                ? input[property]
                : null;
        } catch {
            return null;
        }
    }

    restorePreservedInputs(preserved) {
        if (!preserved || this.destroyed) {
            return;
        }

        const occurrences = new Map();

        const inputs = this.getElements(
            this.element,
            "input, textarea, select"
        );

        for (const input of inputs) {
            if (
                !this.belongsToComponent(input) ||
                !LiveDirectives.has(input, "live:input")
            ) {
                continue;
            }

            const identity = this.getInputIdentity(input);

            const index = occurrences.get(identity) || 0;

            occurrences.set(identity, index + 1);

            const previous = preserved.get(
                `${identity}:${index}`
            );

            if (!previous) {
                continue;
            }

            if (input.type !== "file") {
                input.value = previous.value;
            }

            input.checked = previous.checked;

            if (input.tagName === "SELECT") {
                for (
                    let optionIndex = 0;
                    optionIndex < input.options.length;
                    optionIndex++
                ) {
                    input.options[optionIndex].selected =
                        previous.selectedOptions.includes(optionIndex);
                }
            }

            if (previous.focused) {
                input.focus({ preventScroll: true });

                if (
                    typeof input.setSelectionRange === "function" &&
                    previous.selectionStart !== null &&
                    previous.selectionEnd !== null
                ) {
                    try {
                        input.setSelectionRange(
                            previous.selectionStart,
                            previous.selectionEnd
                        );
                    } catch {
                        // Unsupported input types cannot restore selection.
                    }
                }
            }
        }
    }

    readInput(input) {
        if (!input) {
            return undefined;
        }

        if (input.type === "checkbox") {
            return input.checked;
        }

        if (input.type === "radio") {
            const model = this.runtime.getModelDirective(input);

            if (!model) {
                return input.checked ? input.value : null;
            }

            const selected = this.getModelInputs().find(candidate => {
                const candidateModel =
                    this.runtime.getModelDirective(candidate);

                return (
                    candidate.type === "radio" &&
                    candidateModel?.field === model.field &&
                    candidate.checked
                );
            });

            return selected?.value ?? null;
        }

        if (
            input.tagName === "SELECT" &&
            input.multiple
        ) {
            return Array.from(
                input.selectedOptions,
                option => option.value
            );
        }

        if (input.type === "file") {
            return input.files?.length === 1
                ? input.files[0]
                : Array.from(input.files || []);
        }

        return input.value;
    }

    resetInput(input) {
        if (!input || !this.belongsToComponent(input)) {
            return;
        }

        const initial = this.initialValues.get(input);

        if (!initial) {
            return;
        }

        if (input.type !== "file") {
            input.value = initial.value;
        }

        input.checked = initial.checked;

        if (input.tagName === "SELECT") {
            for (
                let index = 0;
                index < input.options.length;
                index++
            ) {
                input.options[index].selected =
                    initial.selectedOptions.includes(index);
            }
        }

        const eventName =
            input.tagName === "SELECT" ||
            input.type === "checkbox" ||
            input.type === "radio" ||
            input.type === "file"
                ? "change"
                : "input";

        input.dispatchEvent(
            new Event(eventName, { bubbles: true })
        );
    }

    collectForm(form) {
        const data = {};

        new FormData(form).forEach((value, key) => {
            // File uploads require a separate upload protocol.
            if (value instanceof File) {
                return;
            }

            if (
                Object.prototype.hasOwnProperty.call(data, key)
            ) {
                data[key] = Array.isArray(data[key])
                    ? [...data[key], value]
                    : [data[key], value];
            } else {
                data[key] = value;
            }
        });

        return data;
    }

    async update(field, value) {
        if (this.destroyed) {
            return;
        }

        this.pendingUpdates[field] = value;

        try {
            return await this.request({
                updates: {
                    [field]: value,
                },
            });
        } finally {
            // Do not clear a newer update for the same field.
            if (this.pendingUpdates[field] === value) {
                delete this.pendingUpdates[field];
            }
        }
    }

    scheduleUpdate(field, value, delay = 300) {
        this.schedule(`model:${field}`, delay, () => {
            this.update(field, value).catch(() => {});
        });
    }

    schedule(key, delay, callback) {
        if (this.destroyed) {
            return;
        }

        this.cancelScheduled(key);

        const timer = setTimeout(() => {
            this.debounceTimers.delete(key);

            if (!this.destroyed) {
                callback();
            }
        }, delay);

        this.debounceTimers.set(key, timer);
    }

    cancelScheduled(key) {
        const timer = this.debounceTimers.get(key);

        if (timer !== undefined) {
            clearTimeout(timer);
            this.debounceTimers.delete(key);
        }
    }

    async call(action, params = [], kwargs = {}) {
        if (this.destroyed) {
            return;
        }

        return this.request({
            action,
            params,
            kwargs,
        });
    }

    async submit(action, form) {
        if (this.destroyed) {
            return;
        }

        return this.request({
            action,
            params: [],
            updates: { ...this.pendingUpdates },
            data: this.collectForm(form),
        });
    }

    async validateField(input) {
        if (
            !input ||
            !this.belongsToComponent(input) ||
            this.destroyed
        ) {
            return null;
        }

        const validation =
            this.runtime.getValidationDirective(input);

        const model =
            this.runtime.getModelDirective(input);

        const fieldName =
            validation?.field || model?.field || input.name;

        if (!fieldName) {
            return null;
        }

        const form =
            input.form || this.element.querySelector("form");

        if (!form) {
            return null;
        }

        const result = await this.request(
            {
                validate: {
                    field: fieldName,
                    data: this.collectForm(form),
                },
            },
            {
                preserveDOM: true,
                loading: false,
            }
        );

        return result?.validation || null;
    }

    updateValidationMessages(result) {
        if (!result || this.destroyed) {
            return;
        }

        const field = result.field
            ? this.findField(result.field)
            : null;

        const errors = result.errors || [];
        const nonFieldErrors =
            result.non_field_errors || [];

        if (result.field) {
            this.renderErrors(result.field, errors);
        }

        this.renderErrors("__all__", nonFieldErrors);

        const invalid = Boolean(
            errors.length || nonFieldErrors.length
        );

        if (field) {
            field.setAttribute(
                "aria-invalid",
                String(Boolean(errors.length))
            );

            field.closest(".live-field")
                ?.classList.toggle(
                    "has-errors",
                    Boolean(errors.length)
                );
        }
    }

    renderErrors(fieldName, messages = []) {
        const container =
            this.findErrorContainer(fieldName);

        if (!container) {
            return;
        }

        container.replaceChildren();

        for (const message of messages) {
            const item = document.createElement("li");

            item.textContent = String(message);

            container.appendChild(item);
        }

        container.hidden = messages.length === 0;
    }

    findField(fieldName) {
        return this.getModelInputs().find(input => {
            const model =
                this.runtime.getModelDirective(input);

            return model?.field === fieldName;
        }) || this.getElements(this.element, "*").find(input => {
            const validation =
                this.runtime.getValidationDirective(input);

            return (
                this.belongsToComponent(input) &&
                validation?.field === fieldName
            );
        }) || null;
    }

    findErrorContainer(fieldName) {
        return this.getElements(
            this.element,
            "[data-live-errors]"
        ).find(container =>
            this.belongsToComponent(container) &&
            container.dataset.liveErrors === fieldName
        ) || null;
    }

    async request(payload, options = {}) {
        const execute = async () => {
            if (this.destroyed) {
                return undefined;
            }

            const showLoading = options.loading !== false;

            if (showLoading) {
                this.setLoading(true, payload.action);
            }

            try {
                const response = await fetch(this.url, {
                    method: "POST",
                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                        "X-CSRFToken":
                            this.runtime.getCsrfToken(),
                    },

                    body: JSON.stringify({
                        live: true,
                        snapshot: this.snapshot,
                        ...payload,
                    }),
                });

                let result;

                try {
                    result = await response.json();
                } catch {
                    throw new Error(
                        "Invalid response from Live endpoint."
                    );
                }

                if (!response.ok) {
                    const error = result?.error;

                    throw new Error(
                        typeof error === "string"
                            ? error
                            : error?.message ||
                              `Live request failed (${response.status}).`
                    );
                }

                if (this.destroyed) {
                    return result;
                }

                if (result.snapshot) {
                    this.snapshot = result.snapshot;

                    this.element.dataset.liveSnapshot =
                        result.snapshot;
                }

                if (result.state) {
                    this.state = result.state;
                }

                if (result.validation) {
                    this.updateValidationMessages(
                        result.validation
                    );
                }

                if (
                    !options.preserveDOM &&
                    result.html
                ) {
                    this.replaceHTML(result.html);
                }

                this.runtime.emit("live:updated", {
                    component: this,
                    result,
                });

                return result;
            } catch (error) {
                if (!this.destroyed) {
                    this.runtime.emit("live:error", {
                        component: this,
                        error,
                    });

                    console.error(
                        "[Djangospice Live]",
                        error
                    );
                }

                throw error;
            } finally {
                if (
                    showLoading &&
                    !this.destroyed
                ) {
                    this.setLoading(false);
                }
            }
        };

        // Snapshot-changing requests must execute in order.
        const task = this.requestQueue.then(
            execute,
            execute
        );

        this.requestQueue = task.catch(() => undefined);

        return task;
    }

    replaceHTML(html) {
        if (this.destroyed) {
            return;
        }

        const preservedInputs =
            this.capturePreservedInputs();

        const template =
            document.createElement("template");

        template.innerHTML = html;

        // Keep nested Live component instances alive.
        this.preserveNestedComponents(template.content);

        // Replace only this component's contents.
        this.element.replaceChildren(
            ...template.content.childNodes
        );

        // The replacement DOM has a new reset/dirty baseline.
        this.initialValues = new WeakMap();

        this.captureInitialState();

        // Remove instances whose elements were actually detached.
        this.runtime.cleanupDetachedComponents();

        // Mount nested components introduced by this response.
        this.runtime.mount(this.element);

        this.runtime.emit("live:rendered", {
            component: this,
            element: this.element,
        });

        this.restorePreservedInputs(preservedInputs);
    }

    preserveNestedComponents(fragment) {
        const existing = this.getNestedComponents();

        if (!existing.length) {
            return;
        }

        const incoming = [
            ...fragment.querySelectorAll("[data-live]")
        ];

        for (const currentRoot of existing) {
            const id = currentRoot.dataset.liveId;

            if (!id) {
                continue;
            }

            const replacement = incoming.find(element =>
                element.dataset.liveId === id
            );

            if (replacement) {
                replacement.replaceWith(currentRoot);
            }
        }
    }

    getNestedComponents() {
        return this.getElements(
            this.element,
            "[data-live]"
        ).filter(element =>
            element !== this.element &&
            element.parentElement?.closest("[data-live]") ===this.element
        );
    }

    setLoading(loading, action = null) {
        if (this.destroyed) {
            return;
        }

        this.busy = loading;

        const elements = this.getElements(
            this.element,
            "*"
        );

        for (const element of elements) {
            if (!this.belongsToComponent(element)) {
                continue;
            }

            if (
                !LiveDirectives.matchesTarget(
                    element,
                    action
                )
            ) {
                continue;
            }

            const directive = LiveDirectives.find(
                element,
                "live:loading"
            );

            if (!directive) {
                continue;
            }

            if (
                LiveDirectives.modifier(
                    directive,
                    "attr"
                )
            ) {
                const attribute =
                    directive.value || "disabled";

                if (loading) {
                    if (
                        !this.loadingAttributes.has(element)
                    ) {
                        this.loadingAttributes.set(
                            element,
                            {
                                name: attribute,
                                existed:
                                    element.hasAttribute(attribute),
                                value:
                                    element.getAttribute(attribute),
                            }
                        );
                    }

                    element.setAttribute(attribute, "");
                } else {
                    const previous =
                        this.loadingAttributes.get(element);

                    if (previous?.name === attribute) {
                        if (previous.existed) {
                            element.setAttribute(
                                attribute,
                                previous.value ?? ""
                            );
                        } else {
                            element.removeAttribute(attribute);
                        }

                        this.loadingAttributes.delete(element);
                    }
                }

                continue;
            }

            if (loading) {
                if (!this.loadingHidden.has(element)) {
                    this.loadingHidden.set(
                        element,
                        element.hidden
                    );
                }

                element.hidden = false;
            } else if (
                this.loadingHidden.has(element)
            ) {
                element.hidden =
                    this.loadingHidden.get(element);

                this.loadingHidden.delete(element);
            }
        }

        this.element.toggleAttribute(
            "data-live-loading",
            loading
        );
    }

    destroy() {
        if (this.destroyed) {
            return;
        }

        this.destroyed = true;

        for (const timer of this.debounceTimers.values()) {
            clearTimeout(timer);
        }

        this.debounceTimers.clear();

        this.pendingUpdates = {};

        this.runtime.unregister(this.id, this);
    }
}
