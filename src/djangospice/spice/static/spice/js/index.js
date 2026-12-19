import { Bootstrap } from "./runtime/index.js";
import { Job, Notification } from "./services/index.js";
import { Live } from "./live/index.js";


const app = Bootstrap.app({
    name: "Djangospice",
    root: document,
});


globalThis.djangospice = app;


Bootstrap.boot(app);


app.services.register(
    "job", 
    new Job(app)
);

app.services.register(
    "notification", 
    new Notification(app)
);

app.services.register(
    "live", 
    new Live(app)
);


export { app };

export default app;