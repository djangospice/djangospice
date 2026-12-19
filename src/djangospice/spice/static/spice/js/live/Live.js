import { LiveRuntime } from "./Runtime";

export class Live{
    constructor(options = {}) {
        this.options = options;
        this.runtime = new LiveRuntime(options);
    }

    initialize(app) {
        this.app = app;

        const root = app.root || document;

        this.start(root);
    }

    start(root) {
        this.runtime.start(root);
    }

    stop() {
        this.runtime.stop();
    }
}