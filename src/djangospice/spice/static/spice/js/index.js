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


export { app };

export default app;