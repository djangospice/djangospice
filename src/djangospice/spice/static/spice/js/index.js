/**
 * Djangospice Application
 */

import {createApplication} from "./runtime/Bootstrap.js";

import {registerServices} from "./runtime/register.js";

import {SocketService, JobService, NotificationService} from "./services/index.js";

import {LiveService } from "./live/index.js";


/**
 * Create application.
 */
const app = createApplication({
    name: "Djangospice",
    root: document,
    autoMount: true,
});


/**
 * Expose application globally.
 */
globalThis.djangospice = app;


/**
 * Register core application services.
 */
registerServices(app);


/**
 * Register Djangospice event services.
 *
 * These names are deliberately distinct from the
 * underlying socket and job queue services.
 */
app.services.register(
    "socketEvents",
    new SocketService(app)
);

app.services.register(
    "jobEvents",
    new JobService(app)
);

app.services.register(
    "notificationEvents",
    new NotificationService(app)
);

app.services.register(
    "liveService",
    new LiveService(app)
);


/**
 * Export application instance.
 */
export { app };

export default app;