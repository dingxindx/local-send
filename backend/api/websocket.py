"""
WebSocket 处理器
"""

def register_handlers(socketio):
    """注册WebSocket事件处理器"""
    
    @socketio.on('connect')
    def handle_connect():
        print("Client connected")
    
    @socketio.on('disconnect')
    def handle_disconnect():
        print("Client disconnected")
    
    @socketio.on('ping')
    def handle_ping():
        return 'pong'
