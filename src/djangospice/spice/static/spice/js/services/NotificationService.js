
/**
 * Djangospice Notifications Initializer
 */

export class NotificationService {
    initialize(app) {
        const body = document.body;

        const events = [
            "notification_created",
            "notification_read",
            "notification_read_all",
        ];

        for (const event of events) {
            app.events.on(event, (data) => {
                globalThis.htmx?.trigger(
                    body,
                    "refresh-notifications",
                    data
                );
            });
        }
    }
};
