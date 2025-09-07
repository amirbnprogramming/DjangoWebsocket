```markdown
# Chatroom Messenger

A real-time, single-page messenger application built with **Django**, **Django Channels**, **WebSocket**, and **JavaScript**. This application supports user authentication, private chats, group chats, real-time notifications, and contact management with a responsive front-end and API-driven back-end.

## Features
- **User Authentication**: Login, registration, password reset via email, and logout functionality.
- **Real-Time Messaging**: Private chats and group chats powered by WebSocket for instant message delivery.
- **Group Management**: Create, edit, and delete groups (restricted to group owners), with group avatar, name, owner, and member count display.
- **Private Chats**: Initiate and delete private chats, with unique chat instances to prevent duplicates.
- **Real-Time Notifications**: Instant notifications for new messages, group joins/leaves, and other events.
- **Contact Management**: Add/remove contacts, with a toggle to switch between contact and chat lists.
- **Search Functionality**: Search through chats, groups, and contacts.
- **Responsive UI**: Single-page application with a sidebar for navigation and dynamic chat views.
- **Online Status**: Real-time tracking of users' online/offline status.
- **Message Styling**: Distinct message styling for sender vs. others, with avatars and timestamps, similar to Telegram.
- **Animations & Sounds**: Smooth animations and sound effects for new messages (sound files hosted on the server).

## Prerequisites
Before setting up the project, ensure you have the following installed:
- Python 3.8+
- Django 4.0+
- Django Channels 4.0+
- Redis (for WebSocket channel layer)
- PostgreSQL (recommended database)
- Node.js (for front-end dependencies, if using a JavaScript framework like React)
- Git

## Installation

Follow these steps to set up the project locally:

1. **Clone the Repository**
   ```bash
   git clone https://github.com/yourusername/chatroom-messenger.git
   cd chatroom-messenger
   ```

2. **Set Up a Virtual Environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Python Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

   Example `requirements.txt`:
   ```
   django==4.2
   channels==4.0.0
   channels-redis==4.0.0
   djangorestframework==3.14.0
   psycopg2-binary==2.9.5
   ```

4. **Install Redis**
   - Install Redis locally or use a managed Redis service.
   - For Ubuntu:
     ```bash
     sudo apt-get install redis-server
     sudo systemctl enable redis
     sudo systemctl start redis
     ```
   - Verify Redis is running:
     ```bash
     redis-cli ping
     ```
     Should return `PONG`.

5. **Set Up PostgreSQL**
   - Install PostgreSQL and create a database:
     ```bash
     sudo apt-get install postgresql postgresql-contrib
     createdb chatroom_db
     ```
   - Update `settings.py` with your database configuration:
     ```python
     DATABASES = {
         'default': {
             'ENGINE': 'django.db.backends.postgresql',
             'NAME': 'chatroom_db',
             'USER': 'your_db_user',
             'PASSWORD': 'your_db_password',
             'HOST': 'localhost',
             'PORT': '5432',
         }
     }
     ```

6. **Configure Django Channels**
   - Ensure Redis is configured in `settings.py`:
     ```python
     CHANNEL_LAYERS = {
         'default': {
             'BACKEND': 'channels_redis.core.RedisChannelLayer',
             'CONFIG': {
                 'hosts': [('127.0.0.1', 6379)],
             },
         },
     }
     ```

7. **Apply Database Migrations**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

8. **Install Front-End Dependencies** (if applicable)
   - If using a JavaScript framework (e.g., React), install dependencies:
     ```bash
     cd frontend
     npm install
     ```

9. **Run the Development Server**
   ```bash
   python manage.py runserver
   ```
   - The application will be available at `http://127.0.0.1:8000`.

10. **Run the WebSocket Server**
    - Ensure Django Channels is set up correctly, and Redis is running.
    - The WebSocket connections are handled via `routing.py` and `consumers.py`.

## Project Structure
```
chatroom-messenger/
├── chatroom/                # Main Django app
│   ├── consumers.py         # WebSocket consumers for group chats, private chats, notifications, and online status
│   ├── routing.py           # WebSocket URL routing
│   ├── models.py            # Models for User, Group, PrivateChat, Message, and Notification
│   ├── views.py             # REST API views
│   ├── urls.py              # URL patterns for REST APIs
├── templates/               # HTML templates (e.g., login, registration, chat interface)
├── static/                  # Static files (CSS, JavaScript, sound files)
├── frontend/                # Front-end code (e.g., React or vanilla JS)
├── manage.py                # Django management script
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

## Usage

### 1. **User Authentication**
- **Access the App**: Open `http://127.0.0.1:8000` in your browser to access the login page.
- **Register**: If you don’t have an account, navigate to the registration page to create one.
- **Login**: Enter your credentials to log in. If you’ve forgotten your password, use the "Forgot Password" link to receive a reset email.
- **Password Reset**: Enter your email to receive a password reset link, then set a new password and log in.

### 2. **Navigating the Interface**
- **Sidebar**:
  - Displays the user’s profile picture and information.
  - Contains buttons for logout, adding/removing contacts, and creating new groups.
  - Lists private chats and groups the user is part of, with a toggle to switch between chats and contacts.
  - Includes a search bar to find chats, groups, or contacts.
- **Group List**: Shows group name, owner, member count, and avatar. Click a group to view its chat.
- **Private Chat List**: Displays contacts with avatars and online status. Click a contact to start or view a private chat.

### 3. **Chatting**
- **Group Chats**:
  - Select a group to view messages, group details (name, owner, member count, online members), and edit/delete options (for owners only).
  - Send messages in real-time via WebSocket, with distinct styling for your messages vs. others.
  - Receive notifications for new messages, joins, or leaves.
- **Private Chats**:
  - Select a contact to view or start a private chat. Displays the contact’s avatar, name, and online status.
  - Send messages with real-time delivery and notifications.
  - Delete a private chat to remove all associated messages.

### 4. **Real-Time Features**
- **Notifications**: Receive instant notifications for new messages, group events, or contact updates via WebSocket.
- **Online Status**: See which contacts are online in real-time.
- **Animations & Sounds**: Messages are displayed with smooth animations and sound effects (sound files are served from the server).

### 5. **API Usage**
The application is API-driven. Key endpoints include:
- **User APIs**: `/api/users/profile/` (get user profile), `/api/users/contacts/` (manage contacts).
- **Group APIs**: `/api/groups/` (create/list groups), `/api/groups/<id>/` (edit/delete group), `/api/groups/<id>/messages/` (get messages).
- **Private Chat APIs**: `/api/private-chats/` (create/list chats), `/api/private-chats/<id>/messages/` (get messages).
- **Search API**: `/api/search/` (search chats, groups, contacts).

Use tools like Postman to test APIs. Include authentication tokens in headers for protected endpoints.

### 6. **WebSocket Connections**
- **Group Chat**: Connect to `ws://<host>/ws/group/<group_id>/` for real-time group messaging.
- **Private Chat**: Connect to `ws://<host>/ws/private_chat/<chat_id>/` for private messaging.
- **Notifications**: Connect to `ws://<host>/ws/notifications/<user_id>/` for user notifications.
- **Online Status**: Connect to `ws://<host>/ws/online_status/<user_id>/` for real-time status updates.

## Development Notes
- **Models**:
  - `CustomUser`: Extends Django’s user model with avatar, contacts, and online status.
  - `Group`: Stores group details (name, owner, members, avatar).
  - `PrivateChat`: Represents a unique chat between two users.
  - `Message`: Stores message content, sender, timestamp, and associated group/chat.
  - `Notification`: Handles real-time notifications for messages and events.
- **WebSocket Consumers**:
  - `GroupChatConsumer`: Manages group chat messaging and notifications.
  - `PrivateChatConsumer`: Handles private chat messaging and notifications.
  - `NotificationConsumer`: Delivers real-time notifications to users.
  - `OnlineStatusConsumer`: Tracks and broadcasts user online/offline status.
- **Front-End**:
  - Built as a single-page application (SPA) using vanilla JavaScript or a framework like React.
  - Uses WebSocket for real-time updates and REST APIs for initial data loading.
  - Includes animations (CSS/JS) and sound effects for message delivery.

## Contributing
We welcome contributions! To contribute:
1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/your-feature`).
3. Commit your changes (`git commit -m 'Add your feature'`).
4. Push to the branch (`git push origin feature/your-feature`).
5. Open a pull request.

Please ensure your code follows PEP 8 (Python) and ESLint (JavaScript) standards.

## License
This project is licensed under the MIT License. See the `LICENSE` file for details.

## Contact
For questions or support, open an issue on GitHub or contact the maintainers at `your.email@example.com`.
```

### توضیحات
- این فایل `README.md` به صورت حرفه‌ای و جامع نوشته شده است تا جامعه برنامه‌نویسان بتوانند به راحتی پروژه را نصب، اجرا و توسعه دهند.
- ساختار پروژه، نحوه نصب، پیش‌نیازها، استفاده از API‌ها و WebSocket‌ها، و دستورالعمل‌های مشارکت به وضوح توضیح داده شده‌اند.
- برای استفاده، کافی است این متن را در یک فایل با نام `README.md` ذخیره کنید و در ریشه پروژه خود قرار دهید.
- اگر نیاز به تغییرات خاصی (مثل افزودن جزئیات بیشتر یا تغییر ساختار) دارید، اطلاع دهید تا فایل را اصلاح کنم!
