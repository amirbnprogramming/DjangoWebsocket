import datetime
import json

from channels.generic.websocket import AsyncWebsocketConsumer
import logging

from redis.asyncio import Redis

logger = logging.getLogger(__name__)
redis_client = Redis(host='127.0.0.1', port=6379, db=0, decode_responses=True)


class ChatConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(args, kwargs)
        self.chat_room = None
        self.username = None

    async def connect(self):
        try:
            self.username = self.scope['url_route']['kwargs']['username']
            self.chat_room = self.scope['url_route']['kwargs']['chat_room']
            self.room_group_name  = f'room_{self.chat_room}'

            logger.info(f'username: {self.username}')
            logger.info(f'chat_room: {self.chat_room}')
            logger.info(f'channel name(connection name): {self.channel_name}')

            logger.info(f'room_group_name: {self.room_group_name}')

            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )
            logger.info(f'Add channel ({self.channel_name}) to the group in channel layer.')

            await self.accept()
            logger.info(f'username: {self.username} has connected.')

            logger.info(f'Start retrieving past messages for chat ({self.chat_room}).')
            messages = await self.get_chat_messages(self.chat_room)

            # Send all past messages to the client
            for message_data in messages:
                await self.send(text_data=json.dumps({
                    'message': message_data.get('message', ''),
                    'sender': message_data.get('sender', ''),
                    'group': message_data.get('group', ''),
                    'timestamp': message_data.get('timestamp', ''),
                    'is_history': True
                }))

            logger.info(f'Sent {len(messages)} historical messages to {self.username}')


        except Exception as e:
            print(f"Connection error: {e}")

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        """
        Processes incoming messages from a client via WebSocket.
        - Receives JSON-encoded message from the WebSocket.
        - Extracts the 'message' field and logs it.
        - Forwards the message to the room group via Channel Layer using 'chat.message' type.
        - The 'type' key specifies the Consumer method (chat_message) to handle the message in receiving instances.
        - The 'type' key specifies after an application instance received message from channel layer, which function should be run?
        - The 'message' key contains the actual chat message to be broadcast.
        """
        # Parse the incoming WebSocket message from JSON string to a Python dictionary
        text_data_json = json.loads(text_data)
        logger.info(f'Raw JSON received message from websocket: {text_data_json}')

        # Extract the 'sender' fields(sender, group, message) from the parsed JSON
        sender = text_data_json.get("sender")
        group = text_data_json.get("group")
        message = text_data_json.get("message")

        logger.info(f'Received message from group ({group}) and sender ({sender}) via websocket: {message}')

        # save message Redis
        chat_key = f"chat:{self.chat_room}"
        await redis_client.rpush(chat_key, json.dumps({
            "sender": sender,
            "group": group,
            "message": message,
            "timestamp": str(datetime.datetime.now())
        }))

        # Log the received message for debugging
        logger.info(f'Save the message in redis in chat_key : ({chat_key})')

        # Send the message to the room group via Channel Layer
        await self.channel_layer.group_send(
            self.room_group_name,  # The group name containing channels (application instances)
            {
                "type": "chat_message",  # Specifies the method (send) to handle this message in Consumers
                "message": message,  # The actual chat message to be broadcast
                "sender": sender,
                "group": group,
                "timestamp": str(datetime.datetime.now())
            }
        )

        # Log the message again to confirm it was sent to the group
        logger.info(f'Message send to the group: {self.room_group_name}')

    async def chat_message(self, event):
        """
        Handles messages sent to the group with type 'chat.message'.
        Each application instance of this consumer receives the message from the channel layer
        and sends it to the WebSocket.
        """
        message = event['message']
        sender = event['sender']
        group = event['group']
        timestamp = event['timestamp']

        ready_to_send = json.dumps({
            'message': message,
            'sender': sender,
            'group': group,
            'timestamp': timestamp,
            'is_history': False  # Real-time message, not historical
        })

        logger.info(f'Sending message to WebSocket: {ready_to_send}')

        # Send the message to the WebSocket
        await self.send(text_data=ready_to_send)

    async def get_chat_messages(self, chat_room):
        """
        Retrieve all chat messages for the given username from Redis.
        This assumes messages are stored with keys like chat:{username}:{other_user}
        """
        try:
            # Get all chat keys for this user
            chat_key = f"chat:{chat_room}"
            exists = await redis_client.exists(chat_key)

            if not exists:
                logger.info(f"No messages found for chat room: {chat_room}")
                return []

            messages = await redis_client.lrange(chat_key, 0, -1)

            all_messages = []
            for message in messages:
                try:
                    message_data = json.loads(message)
                    all_messages.append(message_data)
                except json.JSONDecodeError as e:
                    logger.error(f"Error decoding message: {e}")
                    continue

            try:
                all_messages.sort(key=lambda x: x.get('timestamp', ''))
            except Exception as e:
                logger.error(f"Error sorting messages: {e}")

            logger.info(f"Found {len(all_messages)} messages for chat room: {chat_room}")
            return all_messages

        except Exception as e:
            logger.error(f"Error retrieving chat messages: {e}")
            return []
