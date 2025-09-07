from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.contrib.auth.models import AnonymousUser
import logging

logger = logging.getLogger(__name__)

class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        logger.debug(f"Processing WebSocket authentication for scope: {scope['path']}")
        query_string = scope.get('query_string', b'').decode()
        logger.debug(f"Query string: {query_string}")

        # Parse query string safely
        token = ''
        if query_string:
            try:
                query_params = dict(q.split('=', 1) for q in query_string.split('&') if '=' in q)
                token = query_params.get('token', '')
                logger.debug(f"Extracted token: {token[:10]}...")  # Log first 10 chars of token
            except ValueError as e:
                logger.warning(f"Invalid query string format: {query_string}, error: {e}")
                scope['user'] = AnonymousUser()
                await send({
                    'type': 'websocket.close',
                    'code': 4001,
                    'reason': 'Invalid query string format'
                })
                return await self.inner(scope, receive, send)

        try:
            validated_token = await database_sync_to_async(JWTAuthentication().get_validated_token)(token)
            user = await database_sync_to_async(JWTAuthentication().get_user)(validated_token)
            logger.info(f"User authenticated: {user.username}")
            scope['user'] = user
        except Exception as e:
            logger.warning(f"Authentication failed for token: {token[:10]}..., error: {e}")
            scope['user'] = AnonymousUser()
            await send({
                'type': 'websocket.close',
                'code': 4001,
                'reason': 'Authentication failed'
            })
            return await self.inner(scope, receive, send)

        return await self.inner(scope, receive, send)
