import axios from 'axios';

const API_URL = 'http://localhost:4000'; // Replace with your actual API URL

export const sendMessage = async (message) => {
    try {
        const response = await axios.post(`${API_URL}/send`, { message });
        return response.data;
    } catch (error) {
        console.error('Error sending message:', error);
        throw error;
    }
};

export const streamMessages = async (callback) => {
    const eventSource = new EventSource(`${API_URL}/stream`);

    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        callback(data);
    };

    eventSource.onerror = (error) => {
        console.error('Error in streaming:', error);
        eventSource.close();
    };

    return () => {
        eventSource.close();
    };
};