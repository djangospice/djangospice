
const DEFAULT_DEBOUNCE = 300;


class LiveComponent {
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


class LiveDirectives {
    static find(element, directive) {
        if (!element?.attributes) {
            return null;
        }

        for (const attribute of element.attributes) {
            const parts = attribute.name.split(".");
            const name = parts.shift();

            if (name === directive) {
                return {
                    name,
                    value: attribute.value,
                    modifiers: parts,
                    attribute: attribute.name,
                };
            }
        }

        return null;
    }

    static has(element, directive) {
        return this.find(element, directive) !== null;
    }

    static modifier(directive, name) {
        return directive?.modifiers.includes(name) || false;
    }

    static debounce(directive, fallback = 0) {
        const modifier = directive?.modifiers.find(value =>
            /^\d+ms$/.test(value)
        );

        return modifier
            ? Number.parseInt(modifier, 10)
            : fallback;
    }
}


class LiveRuntime {
    constructor(options = {}) {
        this.endpoint = options.endpoint || null;

        this.components = new Map();
        this.events = new EventTarget();

        this.onClick = this.onClick.bind(this);
        this.onSubmit = this.onSubmit.bind(this);
        this.onInput = this.onInput.bind(this);
        this.onChange = this.onChange.bind(this);
        this.onBlur = this.onBlur.bind(this);
    }

    start(root = document) {
        if (this.root) {
            return this;
        }

        this.root = root;

        root.addEventListener("click", this.onClick);
        root.addEventListener("submit", this.onSubmit);
        root.addEventListener("input", this.onInput);
        root.addEventListener("change", this.onChange);
        root.addEventListener("blur", this.onBlur, true);

        this.mount(root);

        return this;
    }

    mount(root) {
        const elements = [];

        if (root.matches?.("[data-live]")) {
            elements.push(root);
        }

        elements.push(
            ...root.querySelectorAll("[data-live]")
        );

        for (const element of elements) {
            if (element.dataset.liveInitialized === "true") {
                continue;
            }

            const config = {
                id: element.dataset.liveId,
                component: element.dataset.liveComponent,
                url: element.dataset.liveUrl || this.endpoint,
                snapshot: element.dataset.liveSnapshot,
            };

            if (
                !config.id ||
                !config.component ||
                !config.url ||
                !config.snapshot
            ) {
                console.error(
                    "[Djangospice Live] Incomplete component configuration.",
                    element
                );

                continue;
            }

            const existing = this.components.get(config.id);

            if (existing) {
                if (existing.element === element) {
                    element.dataset.liveInitialized = "true";
                    continue;
                }

                existing.destroy();
            }

            const component = new LiveComponent(element, this);

            component.initialize();
        }
    }

    register(component) {
        this.components.set(component.id, component);
    }

    unregister(id, component = null) {
        const current = this.components.get(id);

        if (!current) {
            return;
        }

        if (component && current !== component) {
            return;
        }

        this.components.delete(id);

        if (current.element) {
            delete current.element.dataset.liveInitialized;
        }
    }

    cleanupDetachedComponents() {
        for (const component of this.components.values()) {
            if (!component.element.isConnected) {
                component.destroy();
            }
        }
    }

    getModelDirective(input) {
        const directive = LiveDirectives.find(
            input,
            "live:model"
        );

        if (!directive) {
            return null;
        }

        const field = directive.value.trim();

        if (!field) {
            return null;
        }

        const lazy = LiveDirectives.modifier(directive, "lazy");

        return {
            field,
            modifier: lazy ? "lazy" : "input",
            debounce: lazy
                ? 0
                : LiveDirectives.debounce(directive),
        };
    }

    getValidationDirective(input) {
        const directive = LiveDirectives.find(
            input,
            "live:validate"
        );

        if (!directive) {
            return null;
        }

        const modifiers = directive.modifiers;

        const isBlur = modifiers.includes("blur");
        const isChange = modifiers.includes("change");

        return {
            field: directive.value.trim(),
            modifiers,
            debounce: LiveDirectives.debounce(
                directive,
                isBlur || isChange ? 0 : DEFAULT_DEBOUNCE
            ),
        };
    }

    getComponentRoot(element) {
        return element?.closest?.("[data-live]") || null;
    }

    findComponent(element) {
        const root = this.getComponentRoot(element);

        if (!root) {
            return null;
        }

        return this.components.get(root.dataset.liveId) || null;
    }

    findDirectiveTarget(element, directive) {
        const root = this.getComponentRoot(element);

        if (!root) {
            return null;
        }

        let current = element;

        while (current && current !== root) {
            if (LiveDirectives.has(current, directive)) {
                return current;
            }

            current = current.parentElement;
        }

        if (current === root && LiveDirectives.has(root, directive)) {
            return root;
        }

        return null;
    }

    onClick(event) {
        const target = this.findDirectiveTarget(
            event.target,
            "live:click"
        );

        if (!target) {
            return;
        }

        const component = this.findComponent(target);
        const directive = LiveDirectives.find(target, "live:click");
        const action = directive?.value.trim();

        if (!component || !action) {
            return;
        }

        if (LiveDirectives.modifier(directive, "prevent")) {
            event.preventDefault();
        } else if (
            target.tagName === "A" ||
            target.tagName === "BUTTON"
        ) {
            event.preventDefault();
        }

        component.call(action).catch(() => {});
    }

    onSubmit(event) {
        const form = this.findDirectiveTarget(
            event.target,
            "live:submit"
        );

        if (!form || form.tagName !== "FORM") {
            return;
        }

        const component = this.findComponent(form);
        const directive = LiveDirectives.find(form, "live:submit");
        const action = directive?.value.trim();

        if (!component || !action) {
            return;
        }

        event.preventDefault();

        component.submit(action, form).catch(() => {});
    }

    onInput(event) {
        const input = event.target;

        if (!(input instanceof HTMLElement)) {
            return;
        }

        this.handleModel(input, "input");
        this.handleValidation(input, "input");
        this.updateDirtyState(input);
    }

    onChange(event) {
        const input = event.target;

        if (!(input instanceof HTMLElement)) {
            return;
        }

        this.handleModel(input, "change");
        this.handleValidation(input, "change");
        this.updateDirtyState(input);
    }

    onBlur(event) {
        const input = event.target;

        if (!(input instanceof HTMLElement)) {
            return;
        }

        this.handleValidation(input, "blur");
    }

    handleModel(input, eventType) {
        const model = this.getModelDirective(input);

        if (!model) {
            return;
        }

        const component = this.findComponent(input);

        if (!component) {
            return;
        }

        const discrete = (
            input.type === "checkbox" ||
            input.type === "radio" ||
            input.tagName === "SELECT"
        );

        const expectedEvent = (
            model.modifier === "lazy" || discrete
        ) ? "change" : "input";

        if (eventType !== expectedEvent) {
            return;
        }

        const value = component.readInput(input);

        if (value === undefined) {
            return;
        }

        if (model.debounce > 0) {
            component.scheduleUpdate(
                model.field,
                value,
                model.debounce
            );

            return;
        }

        component.update(model.field, value).catch(() => {});
    }

    handleValidation(input, eventType) {
        const directive = this.getValidationDirective(input);

        if (!directive || !directive.field) {
            return;
        }

        const component = this.findComponent(input);

        if (!component) {
            return;
        }

        const modifiers = directive.modifiers;

        const onBlur = modifiers.includes("blur");
        const onChange = modifiers.includes("change");

        if (onBlur && eventType !== "blur") {
            return;
        }

        if (onChange && eventType !== "change") {
            return;
        }

        if (!onBlur && !onChange && eventType !== "input") {
            return;
        }

        this.scheduleValidation(
            component,
            input,
            directive.debounce
        );
    }

    scheduleValidation(component, input, delay = DEFAULT_DEBOUNCE) {
        const directive = this.getValidationDirective(input);
        const fieldName = directive?.field;

        if (!fieldName) {
            return;
        }

        const timerKey = `validate:${fieldName}`;
        const previous = component.debounceTimers.get(timerKey);

        if (previous) {
            clearTimeout(previous);
        }

        const timer = setTimeout(() => {
            component.debounceTimers.delete(timerKey);

            component.validateField(input).catch(() => {});
        }, delay);

        component.debounceTimers.set(timerKey, timer);
    }

    updateDirtyState(input) {
        const component = this.findComponent(input);

        if (!component) {
            return;
        }

        const dirtyFields = new Set();

        for (const modelInput of component.getModelInputs()) {
            if (!component.initialValues.has(modelInput)) {
                continue;
            }

            const model = this.getModelDirective(modelInput);

            if (!model) {
                continue;
            }

            const initial = component.initialValues.get(modelInput);
            const current = component.readInput(modelInput);

            const dirty = (
                JSON.stringify(initial) !==
                JSON.stringify(current)
            );

            modelInput.toggleAttribute("data-live-dirty", dirty);

            modelInput.closest(".live-field")
                ?.classList.toggle("is-dirty", dirty);

            if (dirty) {
                dirtyFields.add(model.field);
            }
        }

        const indicators = [
            ...component.element.querySelectorAll("*")
        ];

        for (const element of indicators) {
            if (
                this.getComponentRoot(element) !== component.element ||
                !LiveDirectives.has(element, "live:dirty")
            ) {
                continue;
            }

            const target = element.getAttribute("live:target");

            const dirty = target
                ? target.split(/[\s,]+/).some(field =>
                    dirtyFields.has(field)
                )
                : dirtyFields.size > 0;

            element.hidden = !dirty;
        }
    }

    getCsrfToken() {
        // Prefer Django's masked token from the rendered form.
        const input = document.querySelector(
            'input[name="csrfmiddlewaretoken"]'
        );

        if (input?.value) {
            return input.value;
        }

        // Fall back to the CSRF cookie.
        const cookie = document.cookie
            .split("; ")
            .find(item => item.startsWith("csrftoken="));

        if (cookie) {
            return decodeURIComponent(
                cookie.slice("csrftoken=".length)
            );
        }

        // Support projects exposing the token through a meta tag.
        return document.querySelector(
            'meta[name="csrf-token"]'
        )?.content || "";
    }

    emit(name, detail) {
        this.events.dispatchEvent(
            new CustomEvent(name, { detail })
        );
    }

    on(name, callback) {
        const listener = event => callback(event.detail);

        this.events.addEventListener(name, listener);

        return () => {
            this.events.removeEventListener(name, listener);
        };
    }

    stop() {
        if (!this.root) {
            return;
        }

        this.root.removeEventListener("click", this.onClick);
        this.root.removeEventListener("submit", this.onSubmit);
        this.root.removeEventListener("input", this.onInput);
        this.root.removeEventListener("change", this.onChange);
        this.root.removeEventListener("blur", this.onBlur, true);

        for (const component of [...this.components.values()]) {
            component.destroy();
        }

        this.components.clear();
        this.root = null;
    }
}

export function createLive(options = {}) {
    return new LiveRuntime(options);
}

export const live = createLive();


function initializeLive() {
    live.start(document);
}


if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initializeLive,
            { once: true }
        );
    } else {
        initializeLive();
    }
}