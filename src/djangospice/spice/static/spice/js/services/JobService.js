
/**
 * Djangospice Jobs Initializer
 */

export class JobService{
    initialize(app) {
        const body = document.body;

        const events = [
            "job_pending",
            "job_started",
            "job_progressed",
            "job_retried",
            "job_completed",
            "job_failed",
        ];

        for (const event of events) {
            app.events.on(event, (data) => {
                globalThis.htmx?.trigger(
                    body,
                    "refresh-jobs",
                    data
                );
            });
        }
    } 
};
