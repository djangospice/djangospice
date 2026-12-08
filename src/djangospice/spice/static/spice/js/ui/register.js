
import { Modal } from "./components/Modal.js";
import { Offcanvas } from "./components/Offcanvas.js";
import { Sidebar } from "./components/Sidebar.js";
import { Dropdown } from "./components/Dropdown.js";
import { Tabs } from "./components/Tabs.js";
import { Collapse } from "./components/Collapse.js";
import { Tooltip } from "./components/Tooltip.js";
import { Toast } from "./components/Toast.js";
import { Table } from "./components/Table.js";
import { Lookup } from "./components/Lookup.js";

import { HTMX } from "./integration/HTMX.js";
import { Router } from "./routing/Router.js";

import { registerElements } from "./elements/register.js";


/* ============================================================
 * Default Definitions
 * ============================================================ */

export const DEFAULT_COMPONENTS = Object.freeze({
    modal: Modal,
    offcanvas: Offcanvas,
    sidebar: Sidebar,
    dropdown: Dropdown,
    tabs: Tabs,
    collapse: Collapse,
    tooltip: Tooltip,
    toast: Toast,
    table: Table,
    lookup: Lookup,
});

export const DEFAULT_SERVICES = Object.freeze({
    router: Router,
});

export const DEFAULT_INTEGRATIONS = Object.freeze({
    htmx: HTMX,
});


/* ============================================================
 * Helpers
 * ============================================================ */

function getDefinitions(defaults, custom = {}) {
    return {
        ...defaults,
        ...custom,
    };
}

function registerDefinitions(registry, definitions, disabled = [], instanceOptions = {}) {
    const excluded = new Set(disabled);

    for (const [name, Definition] of Object.entries(definitions)) {
        if (excluded.has(name)) continue;
        if (registry.has(name)) continue;

        if (typeof Definition !== "function") {
            throw new TypeError(
                `Invalid definition: ${name}`
            );
        }

        registry.register(
            name,
            new Definition(instanceOptions[name] ?? {})
        );
    }
}




/* ============================================================
 * Registration
 * ============================================================ */

/**
 * Register the default Djangospice UI functionality.
 *
 * @param {Application} app
 * @param {Object} options
 * @returns {Application}
 */
export function registerUI(app, options = {}) {
    if (!app) {
        throw new TypeError(
            "registerUI requires an Application instance."
        );
    }

    const {
        components = {},
        services = {},
        integrations = {},

        disabledComponents = [],
        disabledServices = [],
        disabledIntegrations = [],

        componentOptions = {},
        serviceOptions = {},
        integrationOptions = {},

        registerRouter = true,
        registerHTMX = true,
        registerCustomElements = true,

        customElementOptions = {},
    } = options;


    // Components
    registerDefinitions(
        app.components,
        getDefinitions(DEFAULT_COMPONENTS, components),
        disabledComponents,
        componentOptions
    );


    // Services
    registerDefinitions(
        app.services,
        getDefinitions(DEFAULT_SERVICES, services),
        [
            ...disabledServices,
            ...(!registerRouter ? ["router"] : []),
        ],
        serviceOptions
    );


    // Integrations
    registerDefinitions(
        app.integrations,
        getDefinitions(DEFAULT_INTEGRATIONS, integrations),
        [
            ...disabledIntegrations,
            ...(!registerHTMX ? ["htmx"] : []),
        ],
        integrationOptions
    );


    // Custom Elements
    if (registerCustomElements) {
        registerElements(customElementOptions);
    }


    return app;
}
