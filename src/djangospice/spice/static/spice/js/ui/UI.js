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


/**
 * UI Bootstrap
 *
 * Registers the default Djangospice UI components,
 * services, integrations, and custom elements.
 */
export class UI {

    /* ========================================================
     * Default Definitions
     * ======================================================== */

    static COMPONENTS = Object.freeze({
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

    static SERVICES = Object.freeze({
        router: Router,
    });

    static INTEGRATIONS = Object.freeze({
        htmx: HTMX,
    });


    static getDefinitions(defaults, custom = {}) {
        return {
            ...defaults,
            ...custom,
        };
    }

    static registerDefinitions(registry, definitions, disabled = [], instanceOptions = {}) {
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

    static register(app, options = {}) {
        if (!app) {
            throw new TypeError(
                "UIBootstrap.register requires an Application instance."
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
        this.registerDefinitions(
            app.components,
            this.getDefinitions(
                this.COMPONENTS,
                components
            ),
            disabledComponents,
            componentOptions
        );


        // Services
        this.registerDefinitions(
            app.services,
            this.getDefinitions(
                this.SERVICES,
                services
            ),
            [
                ...disabledServices,
                ...(!registerRouter ? ["router"] : []),
            ],
            serviceOptions
        );


        // Integrations
        this.registerDefinitions(
            app.integrations,
            this.getDefinitions(
                this.INTEGRATIONS,
                integrations
            ),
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
}

