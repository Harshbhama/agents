import React, { useEffect, useState } from 'react';
import MessageList from './MessageList';
import MessageInput from './MessageInput';
import useStreamingChat from '../hooks/useStreamingChat';

const Chat: React.FC = () => {
    const [messages, setMessages] = useState<string[]>([]);
    const { sendMessage, receiveMessages } = useStreamingChat();

    useEffect(() => {
        const subscription = receiveMessages((newMessage: string) => {
            setMessages(prevMessages => [...prevMessages, newMessage]);
        });

        return () => {
            subscription.unsubscribe();
        };
    }, [receiveMessages]);

    const handleSendMessage = (message: string) => {
        sendMessage(message);
    };

    return (
        <div>
            <MessageList messages={messages} />
            <MessageInput onSendMessage={handleSendMessage} />
        </div>
    );
};

export default Chat;