from .enums import Channel
from .channels import (
    MailChannel,
    PushChannel,
    SMSChannel,
)


NOTIFICATION_CHANNELS = {
    Channel.MAIL: MailChannel,
    Channel.PUSH: PushChannel,
    Channel.SMS: SMSChannel,
}
