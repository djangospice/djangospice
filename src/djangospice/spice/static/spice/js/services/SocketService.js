
/**
 * Djangospice Socket Initializer
 */

export class SocketService{
    initialize(app) {
        const socket = app.services.get("socket");

        if (!socket) {
            console.warn(
                "Djangospice: Socket service is unavailable."
            );
            return;
        }

        const events = {
            connected: () => {
                console.log("Djangospice: Socket connected.");
            },

            disconnected: () => {
                console.log("Djangospice: Socket disconnected.");
            },

            reconnect_failed: (event) => {
                console.error(
                    "Djangospice: Socket reconnection failed:",
                    event
                );
            },

            error: (event) => {
                console.error(
                    "Djangospice: Socket error:",
                    event
                );
            },
        };

        for (const [event, callback] of Object.entries(events)) {
            socket.on(event, callback);
        }

        if (socket.status === "connected") {
            console.log("Djangospice: Socket connected.");
        }
    }
};
