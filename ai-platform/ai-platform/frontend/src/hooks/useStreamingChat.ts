import { useEffect, useState } from 'react';
import { sendMessage, subscribeToMessages } from '../services/chatApi';
import { Message } from '../types';

const useStreamingChat = () => {
    const [messages, setMessages] = useState<Message[]>([]);
    const [loading, setLoading] = useState<boolean>(false);

    const handleSendMessage = async (content: string) => {
        setLoading(true);
        await sendMessage(content);
        setLoading(false);
    };

    useEffect(() => {
        const unsubscribe = subscribeToMessages((newMessage: Message) => {
            setMessages(prevMessages => [...prevMessages, newMessage]);
        });

        return () => {
            unsubscribe();
        };
    }, []);

    return {
        messages,
        loading,
        handleSendMessage,
    };
};

export default useStreamingChat;