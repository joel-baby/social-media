# Simple Social Media Platform

A minimal social media application built with **React**, **FastAPI**,
and **PostgreSQL**.

## 1. Project Goal

Build a platform where users can publish posts and other users can view
them in a shared feed.

The application focuses on creating and viewing posts. It will not
include likes, comments, follows, messaging, or other social
interactions.

## 2. Core Features

### Users

-   Register an account.
-   Log in and log out.
-   View their own basic profile.

### Posts

-   Create a text post.
-   View posts from all users in a shared feed.
-   View the author's username and the post's creation date.
-   Delete one's own posts.

## 3. Out of Scope

The initial version will not include: - Likes or reactions. -
Comments. - Following or followers. - Direct messaging. - Stories or
reels. - Notifications. - Recommendation algorithms.

## 4. Technology Stack

  Layer             Technology     Responsibility
  ----------------- -------------- --------------------------------
  Frontend          React + Vite   User interface
  Backend           FastAPI        REST API and application logic
  Language          Python         Backend development
  Database          PostgreSQL     Store users and posts
  ORM               SQLAlchemy     Database operations
  Validation        Pydantic       Validate API data
  Authentication    JWT            Authenticate users
  Migrations        Alembic        Manage database schema changes
  API testing       Postman        Test backend endpoints
  Version control   Git + GitHub   Track project changes

## 5. High-Level Architecture

``` text
React frontend
     |
     | HTTP requests / JSON
     v
FastAPI backend
     |
     | SQLAlchemy
     v
PostgreSQL database
```

### Example: Creating a Post

1.  A logged-in user enters text in the React interface.
2.  React sends the post content to the FastAPI backend.
3.  FastAPI validates the request and checks the user's authentication.
4.  The backend stores the post in PostgreSQL.
5.  FastAPI returns the created post.
6.  React displays the new post in the feed.

### Example: Viewing the Feed

1.  React requests the feed from FastAPI.
2.  FastAPI retrieves posts from PostgreSQL.
3.  The backend returns the posts with their authors and creation dates.
4.  React displays them, newest first.

## 6. Initial Database Design

### Users

  Column            Type             Description
  ----------------- ---------------- --------------------------
  id                Integer / UUID   Primary key
  username          String           Unique username
  email             String           Unique email address
  hashed_password   String           Securely hashed password
  created_at        DateTime         Account creation time

### Posts

  Column       Type             Description
  ------------ ---------------- -------------------------------
  id           Integer / UUID   Primary key
  content      Text             Post content
  user_id      Integer / UUID   Foreign key referencing Users
  created_at   DateTime         Post creation time

Relationship: One user can create many posts. Each post belongs to one
user.

## 7. API Endpoints (Planned)

### Authentication

  Method   Endpoint           Purpose
  -------- ------------------ --------------------------------------
  POST     `/auth/register`   Register a user
  POST     `/auth/login`      Log in
  GET      `/auth/me`         Get the currently authenticated user

### Posts

  Method   Endpoint             Purpose
  -------- -------------------- -----------------------
  POST     `/posts`             Create a post
  GET      `/posts`             Get the shared feed
  GET      `/posts/{post_id}`   Get one post
  DELETE   `/posts/{post_id}`   Delete one's own post

Only authenticated users can create posts. A user can delete only their
own posts. Viewing the shared feed can be public.

## 8. Development Roadmap

### Phase 1 --- Environment and Project Setup

-   Install and verify `uv`.
-   Create the backend project with FastAPI.
-   Create the React application using Vite.
-   Set up Git.

### Phase 2 --- Backend Foundation

-   Understand FastAPI routes and request/response models.
-   Configure PostgreSQL.
-   Set up SQLAlchemy.
-   Create the User and Post models.
-   Configure Alembic migrations.

### Phase 3 --- Authentication

-   Implement user registration.
-   Hash passwords securely.
-   Implement login and JWT authentication.
-   Add an endpoint to retrieve the current user.

### Phase 4 --- Post APIs

-   Implement post creation.
-   Implement the shared feed.
-   Implement retrieval of an individual post.
-   Implement deletion with ownership checks.
-   Test endpoints using Postman.

### Phase 5 --- React Frontend

-   Set up the application structure.
-   Build registration and login pages.
-   Build the post creation form.
-   Build the shared feed.
-   Connect React to FastAPI.
-   Handle loading, empty, and error states.

### Phase 6 --- Integration and Testing

-   Test the complete registration and login flow.
-   Verify that users can create posts.
-   Verify that all visitors can view the shared feed.
-   Verify that users cannot delete posts belonging to others.
-   Fix integration and validation errors.

### Phase 7 --- Deployment

-   Prepare environment variables.
-   Deploy the React frontend.
-   Deploy the FastAPI backend.
-   Configure a hosted PostgreSQL database.
-   Test the deployed application.

## 9. Initial Project Structure

``` text
social-media-app/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routes/
│   │   └── services/
│   ├── pyproject.toml
│   └── .env
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── App.jsx
│   └── package.json
│
├── .gitignore
└── README.md
```

## 10. First Milestone

The first working version should allow a user to:

1.  Register and log in.
2.  Write and publish a text post.
3.  See that post in a shared feed.
4.  View posts published by other users.

Keep the first version small. Add features only after this complete flow
works reliably.
