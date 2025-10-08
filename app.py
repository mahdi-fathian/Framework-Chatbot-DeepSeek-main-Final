# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, jsonify
import requests
import sys
import os
import sqlite3

# تنظیم encoding برای Windows
if sys.platform.startswith('win'):
    os.system('chcp 65001 > nul')

app = Flask(__name__)

API_KEY = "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"

def get_bank_response(user_message):
    """استفاده از مدل DeepSeek رایگان از OpenRouter"""
    try:
        system_prompt = """شما دستیار هوشمند بانک مسکن هستید. شما باید به سوالات کاربران در مورد وام مسکن، شرایط بانکی، نرخ سود، مدارک مورد نیاز، حساب‌های سپرده، کارت‌های اعتباری و سایر خدمات بانکی پاسخ دهید. پاسخ‌های شما باید مفید، دقیق، حرفه‌ای و به زبان فارسی باشند. اگر سوالی خارج از حوزه بانک مسکن است، به طور مودبانه به موضوع اصلی بازگردانید. اطلاعات خود را بر اساس دانش عمومی بانک مسکن ارائه دهید."""

        payload = {
            "model": "qwen/qwen3-235b-a22b:free",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            "max_tokens": 500,
            "temperature": 0.7
        }

        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://127.0.0.1:5000",
            "X-Title": "Bank Maskan Chatbot",
        }

        response = requests.post("https://openrouter.ai/api/v1/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"Error calling OpenRouter API: {str(e)}")
        return "متاسفانه در حال حاضر نمی‌توانم پاسخ دهم. لطفا بعدا تلاش کنید یا با شعبه تماس بگیرید."

def init_database():
    """ایجاد دیتابیس و جدول مکالمات"""
    conn = sqlite3.connect('bank_chat.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            user_message TEXT,
            bot_response TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            user_ip TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_conversation(session_id, user_message, bot_response, user_ip):
    """ذخیره مکالمه در دیتابیس"""
    try:
        conn = sqlite3.connect('bank_chat.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO conversations (session_id, user_message, bot_response, user_ip)
            VALUES (?, ?, ?, ?)
        ''', (session_id, user_message, bot_response, user_ip))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error saving conversation: {e}")

def get_conversation_history(session_id, limit=10):
    """دریافت تاریخچه مکالمات"""
    try:
        conn = sqlite3.connect('bank_chat.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT user_message, bot_response, timestamp 
            FROM conversations 
            WHERE session_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (session_id, limit))
        results = cursor.fetchall()
        conn.close()
        return results
    except Exception as e:
        print(f"Error getting conversation history: {e}")
        return []

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/chat', methods=['POST'])
def chat():
    user_message = request.json.get('message')
    session_id = request.json.get('session_id', 'default')
    user_ip = request.remote_addr
    
    if not user_message:
        return jsonify({'error': 'No message provided'}), 400

    try:
        # استفاده از پاسخ‌های از پیش تعریف شده
        bot_response = get_bank_response(user_message)
        
        # ذخیره مکالمه در دیتابیس
        save_conversation(session_id, user_message, bot_response, user_ip)
        
        return jsonify({'response': bot_response})
            
    except Exception as e:
        error_msg = str(e)
        print(f"Error: {error_msg}")
        return jsonify({'error': f'خطای سرور: {error_msg}'}), 500

@app.route('/history/<session_id>')
def get_history(session_id):
    """دریافت تاریخچه مکالمات برای یک session"""
    history = get_conversation_history(session_id, 20)
    return jsonify({'history': history})

@app.route('/stats')
def get_stats():
    """دریافت آمار مکالمات"""
    try:
        conn = sqlite3.connect('bank_chat.db')
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM conversations')
        total_conversations = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(DISTINCT session_id) FROM conversations')
        unique_sessions = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM conversations WHERE DATE(timestamp) = DATE("now")')
        today_conversations = cursor.fetchone()[0]
        
        conn.close()
        
        return jsonify({
            'total_conversations': total_conversations,
            'unique_sessions': unique_sessions,
            'today_conversations': today_conversations
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_database()
    app.run(debug=True, host='0.0.0.0', port=5000)