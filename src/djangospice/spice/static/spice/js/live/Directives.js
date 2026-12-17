
export class LiveDirectives {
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

