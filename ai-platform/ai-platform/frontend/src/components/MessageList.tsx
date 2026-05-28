import React from 'react';
import { Message } from '../types';

interface MessageListProps {
    messages: Message[];
}

const MessageList: React.FC<MessageListProps> = ({ messages }) => {
    return (
        <div className="message-list">
            {messages.map((message, index) => (
                <div key={index} className="message">
                    <strong>{message.sender}:</strong> {message.content}
                </div>
            ))}
        </div>
    );
};

export default MessageList;