import {LiveComponent} from "./Component.js"
import {LiveDirectives} from "./Directives.js"


const DEFAULT_DEBOUNCE = 300;

export class LiveRuntime {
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
