
import { LiveComponent } from "./Component.js";
import { LiveDirectives } from "./Directives.js";

const DEFAULT_DEBOUNCE = 300;

export class LiveRuntime {
    constructor(options = {}) {
        this.endpoint = options.endpoint || null;

        this.components = new Map();
        this.events = new EventTarget();

        this.onceDirectives = new WeakMap();
        this.elementIds = new WeakMap();
        this.nextElementId = 1;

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
        this.restoreInitialInputs();

        return this;
    }

    mount(root) {
        const elements = [];

        if (root.matches?.("[data-live]")) {
            elements.push(root);
        }

        elements.push(...root.querySelectorAll("[data-live]"));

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

    restoreInitialInputs() {
        for (const component of this.components.values()) {
            for (const input of component.getModelInputs()) {
                const model = this.getModelDirective(input);

                if (!model || input.type === "hidden") {
                    continue;
                }

                // Only clear fields whose initial server state is empty.
                const value = component.state[model.field];

                if (
                    value === "" ||
                    value === null ||
                    value === undefined
                ) {
                    input.value = "";
                }
            }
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

        if (!directive || !directive.value) {
            return null;
        }

        const lazy = LiveDirectives.modifier(directive, "lazy");

        return {
            field: directive.value,
            modifier: lazy ? "lazy" : "input",
            debounce: lazy
                ? 0
                : LiveDirectives.debounce(
                    directive,
                    DEFAULT_DEBOUNCE
                ),
        };
    }

    getValidationDirective(input) {
        const directive = LiveDirectives.find(
            input,
            "live:validate"
        );

        if (!directive || !directive.value) {
            return null;
        }

        const onBlur = LiveDirectives.modifier(directive, "blur");
        const onChange = LiveDirectives.modifier(directive, "change");

        return {
            field: directive.value,
            modifiers: directive.modifiers,
            event: onBlur ? "blur" : onChange ? "change" : "input",
            debounce: LiveDirectives.debounce(
                directive,
                onBlur || onChange ? 0 : DEFAULT_DEBOUNCE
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

    getElementId(element) {
        let id = this.elementIds.get(element);

        if (!id) {
            id = this.nextElementId++;
            this.elementIds.set(element, id);
        }

        return id;
    }

    applyEventModifiers(event, element, directive) {
        if (
            LiveDirectives.shouldRunSelf(directive) &&
            event.target !== element
        ) {
            return false;
        }

        if (LiveDirectives.shouldPrevent(directive)) {
            event.preventDefault();
        }

        if (LiveDirectives.shouldStop(directive)) {
            event.stopPropagation();
        }

        if (LiveDirectives.shouldRunOnce(directive)) {
            let consumed = this.onceDirectives.get(element);

            if (!consumed) {
                consumed = new Set();
                this.onceDirectives.set(element, consumed);
            }

            if (consumed.has(directive.attribute)) {
                return false;
            }

            consumed.add(directive.attribute);
        }

        return true;
    }

    handleAction(element, directiveName, options = {}) {
        const directive = LiveDirectives.find(
            element,
            directiveName
        );

        const action = directive?.value?.trim();

        if (!action) {
            return;
        }

        const component = this.findComponent(element);

        if (!component || component.destroyed) {
            return;
        }

        const value = options.withValue
            ? component.readInput(element)
            : undefined;

        const kwargs = {};

        if (
            options.withValue &&
            element.name &&
            value !== undefined
        ) {
            kwargs[element.name] = value;
        }

        const invoke = () => {
            if (component.destroyed) {
                return;
            }

            component.call(
                action,
                options.params || [],
                kwargs
            ).catch(() => {});
        };

        const debounce = Math.max(0, options.debounce ?? 0);

        if (debounce > 0) {
            const key = `action:${directiveName}:${this.getElementId(element)}`;

            component.schedule(key, debounce, invoke);
            return;
        }

        invoke();
    } 

    handleClear(event, element) {
        const component = this.findComponent(element);
        const directive = LiveDirectives.find(element, "live:clear");

        if (!component || !directive?.value) {
            return;
        }

        event.preventDefault();

        if (!this.applyEventModifiers(event, element, directive)) {
            return;
        }

        const target = directive.value.trim();

        if (target === "form") {
            const form = element.closest("form");

            if (!form || this.findComponent(form) !== component) {
                return;
            }

            this.clearForm(form);
            return;
        }

        const input = Array.from(
            component.element.querySelectorAll(
                "input, textarea, select"
            )
        ).find(input =>
            input.name === target &&
            this.getComponentRoot(input) === component.element
        );

        if (!input) {
            return;
        }

        this.clearInput(input);
        input.focus();
    }

    clearForm(form) {
        for (const input of form.querySelectorAll("input, textarea, select")) {
            if (this.getComponentRoot(input) !== this.getComponentRoot(form)) {
                continue;
            }

            this.clearInput(input);
        }

        this.clearFormValidation(form);
    }

    clearInput(input) {
        if (input.disabled || ["button", "submit", "reset", "image"].includes(input.type)) {
            return;
        }

        if (input.type === "checkbox" || input.type === "radio") {
            input.checked = false;
        } else if (input.tagName === "SELECT") {
            if (input.multiple) {
                for (const option of input.options) {
                    option.selected = false;
                }
            } else {
                input.selectedIndex = 0;
            }
        } else {
            input.value = "";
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

        this.clearInputValidation(input);
    }

    clearFormValidation(form) {
        for (const input of form.querySelectorAll("input, textarea, select")) {
            this.clearInputValidation(input);
        }

        const component = this.findComponent(form);

        if (component) {
            const errors = component.element.querySelectorAll(
                "[data-live-error]"
            );

            for (const error of errors) {
                error.textContent = "";
                error.hidden = true;
            }
        }
    }

    clearInputValidation(input) {
        input.removeAttribute("aria-invalid");
        input.classList.remove("has-errors");

        const name = input.name;

        if (!name) {
            return;
        }

        const component = this.findComponent(input);

        if (!component) {
            return;
        }

        const error = component.element.querySelector(
            `[data-live-error-for="${CSS.escape(name)}"]`
        );

        if (error) {
            error.textContent = "";
            error.hidden = true;
        }
    }

    handleReset(event, element) {
        const component = this.findComponent(element);
        const directive = LiveDirectives.find(element, "live:reset");

        if (!component || !directive?.value) {
            return;
        }

        event.preventDefault();

        if (!this.applyEventModifiers(event, element, directive)) {
            return;
        }

        const target = directive.value.trim();

        if (target === "form") {
            const form = element.closest("form");

            if (
                !form ||
                this.getComponentRoot(form) !== component.element
            ) {
                return;
            }

            this.resetForm(form);
            return;
        }

        const input = Array.from(
            component.element.querySelectorAll(
                "input, textarea, select"
            )
        ).find(input =>
            input.name === target &&
            this.getComponentRoot(input) === component.element
        );

        if (!input) {
            return;
        }

        this.resetInput(input);
    }

    resetForm(form) {
        for (const input of form.querySelectorAll("input, textarea, select")) {

            if (this.getComponentRoot(input) !== this.getComponentRoot(form)) {
                continue;
            }

            this.resetInput(input);
        }

        this.clearFormValidation(form);
    }

    resetInput(input) {
        const component = this.findComponent(input);

        if (!component) {
            return;
        }

        component.resetInput(input);
        this.clearInputValidation(input);
    }

    onClick(event) {
        // Handle live:clear.
        const clearTarget = this.findDirectiveTarget(
            event.target,
            "live:clear"
        );

        if (clearTarget) {
            this.handleClear(event, clearTarget);
            return;
        }

        // Handle live:reset.
        const resetTarget = this.findDirectiveTarget(
            event.target,
            "live:reset"
        );

        if (resetTarget) {
            this.handleReset(event, resetTarget);
            return;
        }

        // Handle live:click.
        const target = this.findDirectiveTarget(
            event.target,
            "live:click"
        );

        if (!target) {
            return;
        }

        const component = this.findComponent(target);
        const directive = LiveDirectives.find(target, "live:click");

        if (!component || !directive?.value) {
            return;
        }

        if (
            target.matches("a, button") ||
            target.getAttribute("role") === "button" ||
            LiveDirectives.modifier(directive, "prevent")
        ) {
            event.preventDefault();
        }

        if (!this.applyEventModifiers(event, target, directive)) {
            return;
        }

        this.handleAction(target, "live:click", {
            debounce: LiveDirectives.debounce(directive, 0),
        });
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

        if (!component || !directive?.value) {
            return;
        }

        // A Live submit always takes precedence over native submission.
        event.preventDefault();

        if (!this.applyEventModifiers(event, form, directive)) {
            return;
        }

        component.submit(directive.value, form).catch(() => {});
    }

    onInput(event) {
        const input = event.target;

        if (!(input instanceof HTMLElement)) {
            return;
        }

        this.handleModel(input, "input");
        this.handleValidation(input, "input");

        const directive = LiveDirectives.find(input, "live:input");

        if (directive?.value) {
            if (
                LiveDirectives.modifier(directive, "prevent")
            ) {
                event.preventDefault();
            }

            if (this.applyEventModifiers(event, input, directive)) {
                this.handleAction(input, "live:input", {
                    withValue: true,
                    debounce: LiveDirectives.debounce(
                        directive,
                        DEFAULT_DEBOUNCE
                    ),
                });
            }
        }

        this.updateDirtyState(input);
    }

    onChange(event) {
        const input = event.target;

        if (!(input instanceof HTMLElement)) {
            return;
        }

        this.handleModel(input, "change");
        this.handleValidation(input, "change");

        const directive = LiveDirectives.find(input, "live:select");

        if (directive?.value) {
            if (
                LiveDirectives.modifier(directive, "prevent")
            ) {
                event.preventDefault();
            }

            if (this.applyEventModifiers(event, input, directive)) {
                this.handleAction(input, "live:select", {
                    withValue: true,
                    debounce: LiveDirectives.debounce(directive, 0),
                });
            }
        }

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

        if (!directive) {
            return;
        }

        if (directive.event !== eventType) {
            return;
        }

        const component = this.findComponent(input);

        if (!component) {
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

        component.schedule(timerKey, delay, () => {
            component.validateField(input).catch(() => {});
        });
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
            component.element,
            ...component.element.querySelectorAll("*"),
        ];

        for (const element of indicators) {
            if (
                component.runtime.getComponentRoot(element) !==
                component.element ||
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
        const input = document.querySelector(
            'input[name="csrfmiddlewaretoken"]'
        );

        if (input?.value) {
            return input.value;
        }

        const cookie = document.cookie
            .split("; ")
            .find(item => item.startsWith("csrftoken="));

        if (cookie) {
            try {
                return decodeURIComponent(
                    cookie.slice("csrftoken=".length)
                );
            } catch {
                return cookie.slice("csrftoken=".length);
            }
        }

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
