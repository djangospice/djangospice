import {LiveDirectives} from "./Directives.js"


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
        this.captureInitialState();

        this.runtime.register(this);

        this.element.dataset.liveInitialized = "true";
    }

    getModelInputs() {
        return [...this.element.querySelectorAll("*")].filter(element => {
            if (!this.runtime.getModelDirective(element)) {
                return false;
            }

            return this.runtime.getComponentRoot(element) === this.element;
        });
    }

    captureInitialState() {
        for (const input of this.getModelInputs()) {
            const model = this.runtime.getModelDirective(input);

            if (!model) {
                continue;
            }

            if (!(model.field in this.state)) {
                this.state[model.field] = this.readInput(input);
            }

            this.initialValues.set(input, this.readInput(input));
        }
    }

    readInput(input) {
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

        if (input.tagName === "SELECT" && input.multiple) {
            return Array.from(input.selectedOptions).map(
                option => option.value
            );
        }

        return input.value;
    }

    collectForm(form) {
        const data = {};

        new FormData(form).forEach((value, key) => {
            if (value instanceof File) {
                return;
            }

            if (Object.prototype.hasOwnProperty.call(data, key)) {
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
        this.pendingUpdates[field] = value;

        try {
            return await this.request({
                updates: {
                    [field]: value,
                },
            });
        } finally {
            if (this.pendingUpdates[field] === value) {
                delete this.pendingUpdates[field];
            }
        }
    }

    scheduleUpdate(field, value, delay = 0) {
        const timerKey = `model:${field}`;
        const previous = this.debounceTimers.get(timerKey);

        if (previous) {
            clearTimeout(previous);
        }

        const timer = setTimeout(() => {
            this.debounceTimers.delete(timerKey);

            this.update(field, value).catch(() => {});
        }, delay);

        this.debounceTimers.set(timerKey, timer);
    }

    async call(action, params = []) {
        return this.request({
            action,
            params,
        });
    }

    async submit(action, form) {
        return this.request({
            updates: this.collectForm(form),
            action,
            params: [],
        });
    }

    async validateField(field) {
        const form = field.form || this.element.querySelector("form");

        if (!form) {
            return null;
        }

        const model = this.runtime.getModelDirective(field);

        if (!model?.field) {
            return null;
        }

        const result = await this.request(
            {
                validate: {
                    field: model.field,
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
        if (!result) {
            return;
        }

        const field = result.field
            ? this.findField(result.field)
            : null;

        const errors = result.errors || [];
        const nonFieldErrors = result.non_field_errors || [];

        if (result.field) {
            this.renderErrors(result.field, errors);
        }

        this.renderErrors("__all__", nonFieldErrors);

        const invalid = Boolean(
            errors.length || nonFieldErrors.length
        );

        if (field) {
            field.setAttribute("aria-invalid", String(invalid));

            field.closest(".live-field")
                ?.classList.toggle("has-errors", invalid);
        }
    }

    renderErrors(fieldName, messages) {
        const container = this.findErrorContainer(fieldName);

        if (!container) {
            return;
        }

        container.replaceChildren();

        for (const message of messages) {
            const item = document.createElement("li");
            item.textContent = message;
            container.appendChild(item);
        }
    }

    findField(fieldName) {
        return this.getModelInputs().find(input => {
            const model = this.runtime.getModelDirective(input);

            return model?.field === fieldName;
        }) || null;
    }

    findErrorContainer(fieldName) {
        return [...this.element.querySelectorAll("[data-live-errors]")]
            .find(container => {
                return (
                    this.runtime.getComponentRoot(container) ===
                    this.element &&
                    container.dataset.liveErrors === fieldName
                );
            }) || null;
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
                        "X-CSRFToken": this.runtime.getCsrfToken(),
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
                    this.updateValidationMessages(result.validation);
                }

                if (!options.preserveDOM && result.html) {
                    this.replaceHTML(result.html);
                }

                this.runtime.emit("live:updated", {
                    component: this,
                    result,
                });

                return result;
            } catch (error) {
                this.runtime.emit("live:error", {
                    component: this,
                    error,
                });

                console.error("[Djangospice Live]", error);

                throw error;
            } finally {
                if (showLoading && !this.destroyed) {
                    this.setLoading(false);
                }
            }
        };

        const task = this.requestQueue.then(execute, execute);

        this.requestQueue = task.catch(() => undefined);

        return task;
    }

    replaceHTML(html) {
        const template = document.createElement("template");
        template.innerHTML = html;

        this.preserveNestedComponents(template.content);

        this.element.replaceChildren(
            ...template.content.childNodes
        );

        // Old DOM nodes must not remain in the dirty-state baseline.
        this.initialValues = new WeakMap();

        this.captureInitialState();

        this.runtime.cleanupDetachedComponents();

        this.runtime.mount(this.element);

        this.runtime.emit("live:rendered", {
            component: this,
            element: this.element,
        });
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

            const replacement = incoming.find(element => {
                return element.dataset.liveId === id;
            });

            if (replacement) {
                replacement.replaceWith(currentRoot);
            }
        }
    }

    getNestedComponents() {
        return [
            ...this.element.querySelectorAll("[data-live]")
        ].filter(element => {
            return (
                this.runtime.getComponentRoot(element) ===
                this.element
            );
        });
    }

    setLoading(loading, action = null) {
        this.busy = loading;

        const elements = [...this.element.querySelectorAll("*")];

        for (const element of elements) {
            if (
                this.runtime.getComponentRoot(element) !==
                this.element
            ) {
                continue;
            }

            const target = element.getAttribute("live:target");

            if (
                target &&
                action &&
                !target.split(/[\s,]+/).includes(action)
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

            if (LiveDirectives.modifier(directive, "attr")) {
                const attribute = directive.value.trim() || "disabled";

                if (loading) {
                    if (!this.loadingAttributes.has(element)) {
                        this.loadingAttributes.set(element, {
                            name: attribute,
                            existed: element.hasAttribute(attribute),
                            value: element.getAttribute(attribute),
                        });
                    }

                    element.setAttribute(attribute, "");
                } else {
                    const previous = this.loadingAttributes.get(element);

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
                    this.loadingHidden.set(element, element.hidden);
                }

                element.hidden = false;
            } else if (this.loadingHidden.has(element)) {
                element.hidden = this.loadingHidden.get(element);
                this.loadingHidden.delete(element);
            }
        }

        this.element.toggleAttribute("data-live-loading", loading);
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

        this.runtime.unregister(this.id, this);
    }
}

