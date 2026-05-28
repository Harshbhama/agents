# AI Platform Chat Application

This project is a simple chat application built with React that interacts with a chat API in a streaming manner. It allows users to send and receive messages in real-time.

## Project Structure

```
ai-platform
├── frontend
│   ├── src
│   │   ├── App.tsx               # Main application component
│   │   ├── index.tsx             # Entry point for the React application
│   │   ├── components
│   │   │   ├── Chat.tsx          # Chat interface component
│   │   │   ├── MessageList.tsx    # Component to display messages
│   │   │   └── MessageInput.tsx   # Component for user input
│   │   ├── hooks
│   │   │   └── useStreamingChat.ts # Custom hook for streaming chat logic
│   │   ├── services
│   │   │   └── chatApi.ts         # API interaction functions
│   │   └── types
│   │       └── index.ts           # TypeScript types and interfaces
│   ├── public
│   │   └── index.html             # Main HTML file
│   ├── package.json                # npm configuration file
│   ├── tsconfig.json               # TypeScript configuration file
│   └── README.md                   # Project documentation
```

## Setup Instructions

1. **Clone the repository:**
   ```
   git clone <repository-url>
   cd ai-platform/frontend
   ```

2. **Install dependencies:**
   ```
   npm install
   ```

3. **Run the application:**
   ```
   npm start
   ```

4. **Open your browser:**
   Navigate to `http://localhost:3000` to view the chat application.

## Usage

- Type your message in the input field and press Enter to send it.
- Messages will be displayed in real-time as they are received from the chat API.

## Contributing

Feel free to submit issues or pull requests for improvements or bug fixes.