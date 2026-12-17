
export class LiveDirectives {
    static find(element, directive) {
        if (!element?.attributes) {
            return null;
        }

        for (const attribute of element.attributes) {
            const [name, ...modifiers] = attribute.name.split(".");

            if (name !== directive) {
                continue;
            }

            return {
                name,
                value: attribute.value.trim(),
                modifiers,
                attribute: attribute.name,
            };
        }

        return null;
    }

    static has(element, directive) {
        return this.find(element, directive) !== null;
    }

    static modifier(directive, name) {
        return Boolean(directive?.modifiers.includes(name));
    }

    static debounce(directive, fallback = 0) {
        const modifier = directive?.modifiers.find(value =>
            /^\d+ms$/.test(value)
        );

        return modifier
            ? Number.parseInt(modifier, 10)
            : fallback;
    }

    static target(element) {
        return (element?.getAttribute("live:target") || "")
            .split(/[\s,]+/)
            .filter(Boolean);
    }

    static matchesTarget(element, action) {
        const targets = this.target(element);

        return !targets.length || !action || targets.includes(action);
    }

    static shouldPrevent(directive) {
        return this.modifier(directive, "prevent");
    }

    static shouldStop(directive) {
        return this.modifier(directive, "stop");
    }

    static shouldRunOnce(directive) {
        return this.modifier(directive, "once");
    }

    static shouldRunSelf(directive) {
        return this.modifier(directive, "self");
    }
}
