#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QComboBox, QPushButton, QTextEdit, QGroupBox, QSplitter, QMessageBox, QSpinBox, QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QProgressBar, QScrollArea, QGridLayout, QSizePolicy, QFrame, QAbstractScrollArea, QAbstractItemView, QButtonGroup, QRadioButton
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QIODevice
from PyQt6.QtGui import QFont, QTextCursor, QColor, QTextCharFormat, QSyntaxHighlighter
from PyQt6.QtCore import QRegularExpression
import json
import serial
import serial.tools.list_ports
import time
from jinja2 import Environment, FileSystemLoader
from datetime import datetime
import os
import re

class CommandHighlighter(QSyntaxHighlighter):
    """
    命令语法高亮器，用于为配置命令提供语法高亮显示
    支持关键字、数字、IP地址和注释的高亮
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.highlight_rules = []
        
        # 关键字高亮规则
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor(128, 0, 128))  # 紫色
        keyword_format.setFontWeight(QFont.Weight.Bold)
        keywords = [
            r'interface', r'vlan', r'acl', r'dhcp', r'ip', r'route', r'ospf',
            r'bgp', r'nat', r'firewall', r'security', r'policy', r'area',
            r'port', r'map', r'link', r'aggregation', r'static', r'dynamic'
        ]
        for keyword in keywords:
            pattern = QRegularExpression(r'\b' + keyword + r'\b', QRegularExpression.PatternOption.CaseInsensitiveOption)
            self.highlight_rules.append((pattern, keyword_format))
        
        # 数字高亮规则
        number_format = QTextCharFormat()
        number_format.setForeground(QColor(0, 128, 128))  # 青色
        pattern = QRegularExpression(r'\b\d+\b')
        self.highlight_rules.append((pattern, number_format))
        
        # IP地址高亮规则
        ip_format = QTextCharFormat()
        ip_format.setForeground(QColor(255, 165, 0))  # 橙色
        pattern = QRegularExpression(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')
        self.highlight_rules.append((pattern, ip_format))
        
        # 注释高亮规则
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor(0, 128, 0))  # 绿色
        comment_format.setFontItalic(True)
        pattern = QRegularExpression(r'!.*$|#.*$', QRegularExpression.PatternOption.MultilineOption)
        self.highlight_rules.append((pattern, comment_format))
    
    def highlightBlock(self, text):
        """
        对文本块进行语法高亮处理
        :param text: 要高亮的文本块
        """
        for pattern, format in self.highlight_rules:
            match_iterator = pattern.globalMatch(text)
            while match_iterator.hasNext():
                match = match_iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format)

class SerialThread(QThread):
    """
    串口通信线程类，用于处理串口数据的读写操作
    采用异步线程方式，避免阻塞主线程
    """
    data_received = pyqtSignal(str)  # 接收到数据时发出的信号
    connection_status = pyqtSignal(bool, str)  # 连接状态变化时发出的信号
    error_occurred = pyqtSignal(str)  # 发生错误时发出的信号
    
    def __init__(self, port, baudrate, bytesize, parity, stopbits, flowcontrol):
        """
        初始化串口线程
        :param port: 串口名称
        :param baudrate: 波特率
        :param bytesize: 数据位
        :param parity: 校验位
        :param stopbits: 停止位
        :param flowcontrol: 流控设置
        """
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.flowcontrol = flowcontrol
        self.ser = None
        self.running = False
        self.connected = False
    
    def run(self):
        """
        线程运行方法，负责串口连接和数据接收
        """
        try:
            # 打开串口
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=0.1
            )
            
            # 配置流控
            if self.flowcontrol:
                self.ser.rtscts = True
                self.ser.dsrdtr = True
            else:
                self.ser.rtscts = False
                self.ser.dsrdtr = False
            
            # 连接成功，发送状态信号
            self.connected = True
            self.connection_status.emit(True, f"已连接到串口: {self.port}")
            self.running = True
            
            # 循环接收数据
            while self.running:
                if self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting)
                    try:
                        text = data.decode('utf-8')
                    except UnicodeDecodeError:
                        text = data.decode('gbk', errors='replace')  # 尝试使用GBK解码
                    self.data_received.emit(text)
                time.sleep(0.1)
        except serial.SerialException as e:
            # 串口连接错误
            self.error_occurred.emit(f"串口连接错误: {str(e)}")
            self.connection_status.emit(False, f"连接失败: {str(e)}")
        except Exception as e:
            # 其他未知错误
            self.error_occurred.emit(f"未知错误: {str(e)}")
            self.connection_status.emit(False, f"连接失败: {str(e)}")
        finally:
            # 关闭串口，清理资源
            self.connected = False
            self.running = False
    
    def write_data(self, data):
        """
        写入数据到串口
        :param data: 要写入的数据
        :return: 写入是否成功
        """
        if self.ser and self.connected:
            try:
                self.ser.write(data.encode('utf-8'))
                return True
            except Exception as e:
                self.error_occurred.emit(f"写入错误: {str(e)}")
                return False
        return False
    
    def stop(self):
        """
        停止串口线程
        """
        self.running = False
        if self.ser:
            self.ser.close()
        self.wait()

class SerialTerminal(QWidget):
    """
    串口终端类，用于提供串口通信功能
    支持串口配置、连接管理、命令发送、日志记录等功能
    """
    def __init__(self):
        super().__init__()
        self.serial_thread = None
        self.log = []
        self.common_commands_file = 'common_commands.json'  # 自定义命令保存文件
        self.init_ui()
    
    def init_ui(self):
        """
        初始化串口终端界面
        """
        layout = QVBoxLayout()
        
        # 串口配置栏
        config_layout = QHBoxLayout()
        
        self.port_combo = QComboBox()
        self.refresh_ports()
        config_layout.addWidget(QLabel("串口:"))
        config_layout.addWidget(self.port_combo)
        
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"])
        self.baud_combo.setCurrentText("9600")
        config_layout.addWidget(QLabel("波特率:"))
        config_layout.addWidget(self.baud_combo)
        
        self.data_combo = QComboBox()
        self.data_combo.addItems(["5", "6", "7", "8"])
        self.data_combo.setCurrentText("8")
        config_layout.addWidget(QLabel("数据位:"))
        config_layout.addWidget(self.data_combo)
        
        self.parity_combo = QComboBox()
        self.parity_combo.addItems(["None", "Odd", "Even", "Mark", "Space"])
        self.parity_combo.setCurrentText("None")
        config_layout.addWidget(QLabel("校验位:"))
        config_layout.addWidget(self.parity_combo)
        
        self.stop_combo = QComboBox()
        self.stop_combo.addItems(["1", "1.5", "2"])
        self.stop_combo.setCurrentText("1")
        config_layout.addWidget(QLabel("停止位:"))
        config_layout.addWidget(self.stop_combo)
        
        self.flow_check = QCheckBox("流控")
        config_layout.addWidget(self.flow_check)
        
        # 添加连接状态指示灯
        from PyQt6.QtWidgets import QFrame
        from PyQt6.QtGui import QColor
        
        status_layout = QHBoxLayout()
        status_layout.addWidget(QLabel("连接状态:"))
        
        self.status_indicator = QFrame()
        self.status_indicator.setFixedSize(20, 20)
        self.status_indicator.setStyleSheet("background-color: red; border-radius: 10px;")
        status_layout.addWidget(self.status_indicator)
        
        config_layout.addLayout(status_layout)
        
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        config_layout.addWidget(self.refresh_btn)
        
        self.connect_btn = QPushButton("连接")
        self.connect_btn.clicked.connect(self.toggle_connection)
        config_layout.addWidget(self.connect_btn)
        
        layout.addLayout(config_layout)
        
        # 主分割器 - 左右布局
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧终端显示区域
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        self.terminal_text = QTextEdit()
        self.terminal_text.setReadOnly(True)
        self.terminal_text.setFont(QFont("Courier New", 10))
        self.terminal_text.setStyleSheet("background-color: #000000; color: #00FF00;")
        left_layout.addWidget(self.terminal_text)
        
        # 左侧操作按钮
        left_buttons_layout = QHBoxLayout()
        self.clear_btn = QPushButton("清空")
        self.clear_btn.clicked.connect(self.clear_terminal)
        left_buttons_layout.addWidget(self.clear_btn)
        
        self.save_log_btn = QPushButton("保存日志")
        self.save_log_btn.clicked.connect(self.save_log)
        left_buttons_layout.addWidget(self.save_log_btn)
        
        left_layout.addLayout(left_buttons_layout)
        
        main_splitter.addWidget(left_widget)
        
        # 右侧命令录入区域
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        # 命令输入区域
        command_group = QGroupBox("命令录入")
        command_layout = QVBoxLayout(command_group)
        
        self.command_input = QTextEdit()
        self.command_input.setPlaceholderText("在此输入命令，按Enter键发送，支持多行输入")
        self.command_input.setFont(QFont("Courier New", 10))
        # 捕获Enter键发送命令，Shift+Enter换行
        self.command_input.keyPressEvent = self.custom_key_press_event
        command_layout.addWidget(self.command_input)
        
        command_buttons_layout = QHBoxLayout()
        self.send_btn = QPushButton("发送")
        self.send_btn.clicked.connect(self.send_command)
        command_buttons_layout.addWidget(self.send_btn)
        
        self.send_script_btn = QPushButton("发送脚本")
        self.send_script_btn.clicked.connect(self.send_script)
        command_buttons_layout.addWidget(self.send_script_btn)
        
        command_layout.addLayout(command_buttons_layout)
        right_layout.addWidget(command_group)
        
        # 常用命令区域
        self.common_commands_group = QGroupBox("常用命令")
        self.common_commands_layout = QVBoxLayout(self.common_commands_group)
        
        # 命令网格布局
        self.commands_grid = QGridLayout()
        
        # 加载常用命令
        self.load_common_commands()
        
        # 添加命令网格到布局
        self.common_commands_layout.addLayout(self.commands_grid)
        
        # 添加命令按钮
        add_cmd_layout = QHBoxLayout()
        add_cmd_btn = QPushButton("添加命令")
        add_cmd_btn.clicked.connect(self.add_custom_command)
        add_cmd_layout.addWidget(add_cmd_btn)
        
        # 删除命令按钮
        self.delete_cmd_btn = QPushButton("删除选中命令")
        self.delete_cmd_btn.clicked.connect(self.delete_custom_command)
        self.delete_cmd_btn.setEnabled(False)  # 初始不可用
        add_cmd_layout.addWidget(self.delete_cmd_btn)
        
        self.common_commands_layout.addLayout(add_cmd_layout)
        
        right_layout.addWidget(self.common_commands_group)
        
        main_splitter.addWidget(right_widget)
        
        # 设置分割器比例为左右平分
        main_splitter.setSizes([500, 500])
        
        layout.addWidget(main_splitter)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        self.setLayout(layout)
    
    def custom_key_press_event(self, event):
        """
        自定义键盘事件处理：Enter发送命令，Shift+Enter换行
        :param event: 键盘事件
        """
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                # Shift+Enter换行
                QTextEdit.keyPressEvent(self.command_input, event)
            else:
                # Enter发送命令
                self.send_command()
        else:
            # 其他按键正常处理
            QTextEdit.keyPressEvent(self.command_input, event)
    
    def load_common_commands(self):
        """加载常用命令，包括默认命令和自定义命令"""
        import os
        import json
        
        # 定义默认命令
        default_commands = [
            "enable", "configure terminal", "interface vlan 1", "show version", 
            "show interfaces", "show ip interface brief", "show running-config", 
            "show startup-config", "copy running-config startup-config", "exit"
        ]
        
        self.common_commands = default_commands.copy()
        self.command_buttons = []
        self.selected_cmd_index = -1
        
        # 尝试加载自定义命令
        try:
            if os.path.exists(self.common_commands_file):
                with open(self.common_commands_file, 'r', encoding='utf-8') as f:
                    custom_commands = json.load(f)
                    for cmd in custom_commands:
                        if cmd not in self.common_commands:
                            self.common_commands.append(cmd)
        except Exception as e:
            print(f"加载自定义命令失败: {e}")
        
        # 清除现有按钮
        for i in reversed(range(self.commands_grid.count())):
            widget = self.commands_grid.itemAt(i).widget()
            if widget:
                widget.deleteLater()
        
        # 创建命令按钮
        row = 0
        col = 0
        for i, cmd in enumerate(self.common_commands):
            btn = QPushButton(cmd)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, c=cmd, idx=i: self.handle_cmd_btn_click(checked, c, idx))
            self.commands_grid.addWidget(btn, row, col)
            self.command_buttons.append(btn)
            
            col += 1
            if col > 2:  # 每行3个按钮
                col = 0
                row += 1
    
    def handle_cmd_btn_click(self, checked, command, index):
        """处理命令按钮点击事件，管理选中状态"""
        # 清除之前的选中状态
        for btn in self.command_buttons:
            btn.setChecked(False)
        
        # 设置当前按钮为选中状态
        if checked:
            self.command_buttons[index].setChecked(True)
            self.selected_cmd_index = index
            self.delete_cmd_btn.setEnabled(True)
        else:
            self.selected_cmd_index = -1
            self.delete_cmd_btn.setEnabled(False)
        
        # 插入命令到输入框
        self.insert_common_command(command)
    
    def insert_common_command(self, command):
        """插入常用命令到输入框"""
        self.command_input.insertPlainText(command)
    
    def save_common_commands(self):
        """保存自定义命令到文件"""
        import json
        import os
        
        try:
            # 分离默认命令和自定义命令
            default_commands = [
                "enable", "configure terminal", "interface vlan 1", "show version", 
                "show interfaces", "show ip interface brief", "show running-config", 
                "show startup-config", "copy running-config startup-config", "exit"
            ]
            
            custom_commands = [cmd for cmd in self.common_commands if cmd not in default_commands]
            
            # 保存自定义命令
            with open(self.common_commands_file, 'w', encoding='utf-8') as f:
                json.dump(custom_commands, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存自定义命令失败: {e}")
    
    def add_custom_command(self):
        """添加自定义命令"""
        from PyQt6.QtWidgets import QInputDialog, QMessageBox
        
        # 弹出输入对话框
        command, ok = QInputDialog.getText(self, "添加命令", "请输入命令:")
        if ok and command.strip():
            command = command.strip()
            if command not in self.common_commands:
                self.common_commands.append(command)
                self.load_common_commands()  # 重新加载命令按钮
                self.save_common_commands()  # 保存到文件
                QMessageBox.information(self, "成功", f"命令 '{command}' 已添加")
            else:
                QMessageBox.warning(self, "警告", "该命令已存在")
    
    def delete_custom_command(self):
        """删除选中的命令"""
        from PyQt6.QtWidgets import QMessageBox
        
        if self.selected_cmd_index >= 0:
            # 确认删除
            reply = QMessageBox.question(self, "确认删除", 
                                        f"确定要删除命令 '{self.common_commands[self.selected_cmd_index]}' 吗？",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No)
            
            if reply == QMessageBox.StandardButton.Yes:
                del self.common_commands[self.selected_cmd_index]
                self.load_common_commands()  # 重新加载命令按钮
                self.save_common_commands()  # 保存到文件
                self.delete_cmd_btn.setEnabled(False)
                QMessageBox.information(self, "成功", "命令已删除")
    
    def refresh_ports(self):
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        
        # 对串口进行排序，便于用户选择
        ports = sorted(ports, key=lambda p: p.device)
        
        for port in ports:
            # 显示设备路径和描述，例如：/dev/ttyUSB0 - USB-Serial Controller
            display_text = f"{port.device} - {port.description}" if port.description else port.device
            # 添加绿色样式，因为这些都是实际连接的设备
            self.port_combo.addItem(display_text, userData=port.device)
            # 设置绿色样式
            index = self.port_combo.count() - 1
            self.port_combo.setItemData(index, QColor(0, 128, 0), Qt.ItemDataRole.ForegroundRole)
    
    def toggle_connection(self):
        if self.serial_thread and self.serial_thread.connected:
            self.disconnect_serial()
        else:
            self.connect_serial()
    
    def connect_serial(self):
        # 获取真实的设备路径，而不是显示文本
        port = self.port_combo.currentData() if self.port_combo.currentData() else self.port_combo.currentText()
        if not port:
            QMessageBox.warning(self, "警告", "请选择一个串口")
            return
        
        try:
            baudrate = int(self.baud_combo.currentText())
            bytesize = int(self.data_combo.currentText())
            parity_map = {"None": serial.PARITY_NONE, "Odd": serial.PARITY_ODD, "Even": serial.PARITY_EVEN, "Mark": serial.PARITY_MARK, "Space": serial.PARITY_SPACE}
            parity = parity_map[self.parity_combo.currentText()]
            stopbits_map = {"1": serial.STOPBITS_ONE, "1.5": serial.STOPBITS_ONE_POINT_FIVE, "2": serial.STOPBITS_TWO}
            stopbits = stopbits_map[self.stop_combo.currentText()]
            flowcontrol = self.flow_check.isChecked()
            
            # 先禁用连接按钮，防止重复点击
            self.connect_btn.setEnabled(False)
            self.connect_btn.setText("连接中...")
            
            self.serial_thread = SerialThread(port, baudrate, bytesize, parity, stopbits, flowcontrol)
            self.serial_thread.data_received.connect(self.append_to_terminal)
            self.serial_thread.connection_status.connect(self.update_connection_status)
            self.serial_thread.error_occurred.connect(self.show_error)
            self.serial_thread.start()
        except Exception as e:
            # 发生异常时恢复按钮状态
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("连接")
            QMessageBox.critical(self, "错误", f"连接失败: {str(e)}")
    
    def disconnect_serial(self):
        if self.serial_thread:
            self.serial_thread.stop()
            self.serial_thread = None
        self.connect_btn.setText("连接")
        self.append_to_terminal("\n=== 串口已断开 ===\n")
        # 更新状态指示灯为红色
        self.status_indicator.setStyleSheet("background-color: red; border-radius: 10px;")
    
    def update_connection_status(self, connected, message):
        # 恢复按钮可用性
        self.connect_btn.setEnabled(True)
        
        if connected:
            self.connect_btn.setText("断开")
            self.append_to_terminal(f"\n=== {message} ===\n")
            # 更新状态指示灯为绿色
            self.status_indicator.setStyleSheet("background-color: green; border-radius: 10px;")
        else:
            self.connect_btn.setText("连接")
            self.append_to_terminal(f"\n=== {message} ===\n")
            # 更新状态指示灯为红色
            self.status_indicator.setStyleSheet("background-color: red; border-radius: 10px;")
    
    def append_to_terminal(self, text):
        self.terminal_text.moveCursor(QTextCursor.MoveOperation.End)
        self.terminal_text.insertPlainText(text)
        self.terminal_text.moveCursor(QTextCursor.MoveOperation.End)
        self.log.append(text)
    
    def send_command(self):
        command = self.command_input.toPlainText().strip()
        if command and self.serial_thread and self.serial_thread.connected:
            # 处理多行命令，逐行发送
            for line in command.split('\n'):
                line = line.strip()
                if line:
                    self.serial_thread.write_data(line + "\r\n")
                    self.append_to_terminal(f"> {line}\r\n")
            self.command_input.clear()
    
    def send_script(self):
        if not self.serial_thread or not self.serial_thread.connected:
            QMessageBox.warning(self, "警告", "请先连接串口设备")
            return
        
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getOpenFileName(self, "选择配置脚本", "", "文本文件 (*.txt *.cfg);;所有文件 (*)", options=options)
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    script = f.readlines()
                
                self.progress_bar.setVisible(True)
                self.progress_bar.setMaximum(len(script))
                
                for i, line in enumerate(script):
                    line = line.strip()
                    if line and not line.startswith('!') and not line.startswith('#'):
                        self.serial_thread.write_data(line + "\r\n")
                        self.append_to_terminal(f"> {line}\r\n")
                        time.sleep(0.1)
                    self.progress_bar.setValue(i + 1)
                
                QMessageBox.information(self, "成功", "脚本发送完成")
                self.progress_bar.setVisible(False)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"发送脚本失败: {str(e)}")
                self.progress_bar.setVisible(False)
    
    def clear_terminal(self):
        self.terminal_text.clear()
        self.log.clear()
    
    def save_log(self):
        if not self.log:
            QMessageBox.warning(self, "警告", "日志为空，无需保存")
            return
        
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getSaveFileName(self, "保存交互日志", "", "日志文件 (*.log);;文本文件 (*.txt);;所有文件 (*)", options=options)
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(''.join(self.log))
                QMessageBox.information(self, "成功", "日志保存成功")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存日志失败: {str(e)}")
    
    def show_error(self, message):
        self.append_to_terminal(f"\n=== 错误: {message} ===\n")
        QMessageBox.warning(self, "错误", message)

class ConfigGenerator:
    """
    配置生成器类，负责根据设备品牌、类型和配置类型生成配置脚本
    使用Jinja2模板引擎，支持多种品牌和设备类型
    """
    def __init__(self):
        """
        初始化配置生成器
        - 创建Jinja2环境
        - 添加自定义过滤器
        - 初始化模板映射字典
        """
        # 创建Jinja2环境，指定模板目录
        self.env = Environment(loader=FileSystemLoader('templates'))
        
        # 添加自定义strftime过滤器，用于模板中的日期格式化
        def do_strftime(format_str):
            return datetime.now().strftime(format_str)
        self.env.filters['strftime'] = do_strftime
        
        # 模板映射字典，定义不同品牌、设备类型和配置类型对应的模板文件
        self.templates = {
            # 主流品牌模板映射
            'cisco': {
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2',
                    'stp': 'cisco_switch_stp.j2',
                    'management': 'cisco_switch_management.j2'
                },
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'firewall': {
                    'security_policy': 'cisco_firewall_security.j2',
                    'zone_policy': 'cisco_firewall_zone.j2',
                    'route': 'cisco_firewall_route.j2',
                    'port_mapping': 'cisco_firewall_portmap.j2'
                }
            },
            'huawei': {
                'switch': {
                    'vlan': 'huawei_switch_vlan.j2',

                    'dhcp': 'huawei_switch_dhcp.j2',
                    'link_aggregation': 'huawei_switch_linkagg.j2',
                    'static_route': 'huawei_switch_static_route.j2',
                    'stp': 'huawei_switch_stp.j2',
                    'management': 'huawei_switch_management.j2'
                },
                'router': {
                    'static_route': 'huawei_router_static_route.j2',
                    'ospf': 'huawei_router_ospf.j2',
                    'interface': 'huawei_router_interface.j2',
                    'nat': 'huawei_router_nat.j2'
                },
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            'h3c': {
                'switch': {
                    'vlan': 'h3c_switch_vlan.j2',

                    'dhcp': 'h3c_switch_dhcp.j2',
                    'link_aggregation': 'h3c_switch_linkagg.j2',
                    'static_route': 'h3c_switch_static_route.j2',
                    'stp': 'h3c_switch_stp.j2',
                    'management': 'h3c_switch_management.j2'
                },
                'router': {
                    'static_route': 'h3c_router_static_route.j2',
                    'ospf': 'h3c_router_ospf.j2',
                    'interface': 'h3c_router_interface.j2',
                    'nat': 'h3c_router_nat.j2'
                },
                'firewall': {
                    'security_policy': 'h3c_firewall_security.j2',
                    'zone_policy': 'h3c_firewall_zone.j2',
                    'route': 'h3c_firewall_route.j2',
                    'port_mapping': 'h3c_firewall_portmap.j2'
                }
            },
            'ruijie': {
                'switch': {
                    'vlan': 'ruijie_switch_vlan.j2',

                    'dhcp': 'ruijie_switch_dhcp.j2',
                    'link_aggregation': 'ruijie_switch_linkagg.j2',
                    'static_route': 'ruijie_switch_static_route.j2',
                    'stp': 'ruijie_switch_stp.j2',
                    'management': 'ruijie_switch_management.j2'
                },
                'router': {
                    'static_route': 'ruijie_router_static_route.j2',
                    'ospf': 'ruijie_router_ospf.j2',
                    'interface': 'ruijie_router_interface.j2',
                    'nat': 'ruijie_router_nat.j2'
                },
                'firewall': {
                    'security_policy': 'ruijie_firewall_security.j2',
                    'zone_policy': 'ruijie_firewall_zone.j2',
                    'route': 'ruijie_firewall_route.j2',
                    'port_mapping': 'ruijie_firewall_portmap.j2'
                }
            },
            # 企业路由品牌映射
            'juniper': {
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'zte': {
                'router': {
                    'static_route': 'huawei_router_static_route.j2',
                    'ospf': 'huawei_router_ospf.j2',
                    'interface': 'huawei_router_interface.j2',
                    'nat': 'huawei_router_nat.j2'
                },
                'switch': {
                    'vlan': 'huawei_switch_vlan.j2',

                    'dhcp': 'huawei_switch_dhcp.j2',
                    'link_aggregation': 'huawei_switch_linkagg.j2',
                    'static_route': 'huawei_switch_static_route.j2'
                }
            },
            'tp-link': {
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'netgear': {
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'd-link': {
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'netcore': {
                'router': {
                    'static_route': 'cisco_router_static_route.j2',
                    'ospf': 'cisco_router_ospf.j2',
                    'interface': 'cisco_router_interface.j2',
                    'nat': 'cisco_router_nat.j2'
                },
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            # 企业交换机品牌映射
            'dell emc': {
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'arista': {
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',

                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            'extreme': {
                'switch': {
                    'vlan': 'cisco_switch_vlan.j2',
                    'acl': 'cisco_switch_acl.j2',
                    'dhcp': 'cisco_switch_dhcp.j2',
                    'link_aggregation': 'cisco_switch_linkagg.j2',
                    'static_route': 'cisco_switch_static_route.j2'
                }
            },
            # 企业防火墙品牌映射
            '深信服': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '天融信': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '山石网科': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '奇安信': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '启明星辰': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '迪普科技': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            '绿盟科技': {
                'firewall': {
                    'security_policy': 'huawei_firewall_security.j2',
                    'zone_policy': 'huawei_firewall_zone.j2',
                    'route': 'huawei_firewall_route.j2',
                    'port_mapping': 'huawei_firewall_portmap.j2'
                }
            },
            'fortinet': {
                'firewall': {
                    'security_policy': 'cisco_firewall_security.j2',
                    'zone_policy': 'cisco_firewall_zone.j2',
                    'route': 'cisco_firewall_route.j2',
                    'port_mapping': 'cisco_firewall_portmap.j2'
                }
            },
            'check point': {
                'firewall': {
                    'security_policy': 'cisco_firewall_security.j2',
                    'zone_policy': 'cisco_firewall_zone.j2',
                    'route': 'cisco_firewall_route.j2',
                    'port_mapping': 'cisco_firewall_portmap.j2'
                }
            },
            'palo alto networks': {
                'firewall': {
                    'security_policy': 'cisco_firewall_security.j2',
                    'zone_policy': 'cisco_firewall_zone.j2',
                    'route': 'cisco_firewall_route.j2',
                    'port_mapping': 'cisco_firewall_portmap.j2'
                }
            }
        }
    
    def validate_ip(self, ip):
        """
        验证IP地址格式是否正确
        :param ip: 要验证的IP地址
        :return: 是否是有效的IP地址
        """
        pattern = r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$'
        if not re.match(pattern, ip):
            return False
        parts = list(map(int, ip.split('.')))
        return all(0 <= part <= 255 for part in parts)
    
    def validate_subnet_mask(self, mask):
        """
        验证子网掩码格式是否正确
        :param mask: 要验证的子网掩码
        :return: 是否是有效的子网掩码
        """
        return self.validate_ip(mask)
    
    def validate_vlan_id(self, vlan_id):
        """
        验证VLAN ID是否在有效范围内（1-4094）
        :param vlan_id: 要验证的VLAN ID
        :return: 是否是有效的VLAN ID
        """
        try:
            vlan_id = int(vlan_id)
            return 1 <= vlan_id <= 4094
        except ValueError:
            return False
    
    def generate_config(self, brand, device_type, config_type, params):
        """
        生成配置脚本
        :param brand: 设备品牌
        :param device_type: 设备类型（switch, router, firewall）
        :param config_type: 配置类型（vlan, acl, dhcp, etc.）
        :param params: 配置参数
        :return: 生成的配置脚本
        :raises ValueError: 当模板不存在或生成失败时
        """
        try:
            template_name = self.templates[brand][device_type][config_type]
            template = self.env.get_template(template_name)
            return template.render(**params)
        except KeyError as e:
            raise ValueError(f"不支持的模板: {e}")
        except Exception as e:
            raise ValueError(f"生成配置失败: {str(e)}")

class DeviceConfigWidget(QWidget):
    """
    设备配置窗口类，负责生成设备配置界面和处理配置生成逻辑
    支持交换机、路由器、防火墙等多种设备类型的配置
    """
    def __init__(self, device_type, parent=None):
        """
        初始化设备配置窗口
        :param device_type: 设备类型（switch, router, firewall）
        :param parent: 父窗口
        """
        super().__init__(parent)
        self.device_type = device_type
        self.config_generator = ConfigGenerator()
        
        # 添加配置记录功能
        self.config_records = []  # 存储配置记录，格式：{'timestamp': datetime, 'device_type': str, 'brand': str, 'config_type': str, 'config_content': str}
        self.max_records = 10  # 最多保存10条记录
        
        # 初始化生成树配置参数，确保所有设备类型都有这些属性
        self.stp_mode = "RSTP"
        self.stp_enabled = True
        
        self.init_ui()
    
    def init_ui(self):
        """
        初始化设备配置界面
        - 创建主分割器布局
        - 配置左侧配置面板
        - 配置右侧预览面板
        """
        layout = QVBoxLayout()
        
        # 主分割器，左右布局
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.setChildrenCollapsible(True)  # 允许子部件折叠
        
        # 左侧配置面板
        config_panel = QWidget()
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(5, 5, 5, 5)
        config_layout.setSpacing(5)
        
        # 品牌选择区域
        brand_layout = QHBoxLayout()
        brand_layout.addWidget(QLabel("品牌:"))
        self.brand_combo = QComboBox()
        
        # 根据设备类型添加不同的品牌
        if self.device_type == "router":
            # 企业路由品牌
            self.brand_combo.addItems(["Huawei", "H3C", "Cisco", "Ruijie", "Juniper", "ZTE", "TP-Link", "NETGEAR", "D-Link", "Netcore"])
        elif self.device_type == "switch":
            # 企业交换机品牌
            self.brand_combo.addItems(["Huawei", "H3C", "Cisco", "Ruijie", "Juniper", "ZTE", "TP-Link", "Dell EMC", "Arista", "Extreme"])
        elif self.device_type == "firewall":
            # 企业防火墙品牌
            self.brand_combo.addItems(["Huawei", "H3C", "深信服", "天融信", "山石网科", "奇安信", "启明星辰", "迪普科技", "绿盟科技", "Cisco", "Fortinet", "Check Point", "Juniper", "Palo Alto Networks", "Ruijie"])
        
        brand_layout.addWidget(self.brand_combo)
        config_layout.addLayout(brand_layout)
        
        # 接口数量配置（仅交换机）
        if self.device_type == "switch":
            interface_layout = QGroupBox("接口数量配置")
            interface_form_layout = QHBoxLayout(interface_layout)
            interface_form_layout.setContentsMargins(5, 5, 5, 5)
            interface_form_layout.setSpacing(15)
            
            # 百兆口配置
            fe_layout = QVBoxLayout()
            fe_layout.addWidget(QLabel("百兆口数量:"))
            self.fast_ethernet_count = QSpinBox()
            self.fast_ethernet_count.setRange(0, 52)
            self.fast_ethernet_count.setValue(0)
            fe_layout.addWidget(self.fast_ethernet_count)
            interface_form_layout.addLayout(fe_layout)
            
            # 千兆口配置
            ge_layout = QVBoxLayout()
            ge_layout.addWidget(QLabel("千兆口数量:"))
            self.gigabit_ethernet_count = QSpinBox()
            self.gigabit_ethernet_count.setRange(0, 52)
            self.gigabit_ethernet_count.setValue(0)
            ge_layout.addWidget(self.gigabit_ethernet_count)
            interface_form_layout.addLayout(ge_layout)
            
            # 万兆口配置
            te_layout = QVBoxLayout()
            te_layout.addWidget(QLabel("万兆口数量:"))
            self.ten_gigabit_ethernet_count = QSpinBox()
            self.ten_gigabit_ethernet_count.setRange(0, 8)
            self.ten_gigabit_ethernet_count.setValue(0)
            te_layout.addWidget(self.ten_gigabit_ethernet_count)
            interface_form_layout.addLayout(te_layout)
            
            config_layout.addWidget(interface_layout)
        
        # 配置类型选择区域
        self.config_type_stack = QWidget()
        self.config_type_stack_layout = QVBoxLayout(self.config_type_stack)
        
        # 添加滚动区域，实现左侧功能区上下拉动
        scroll_area = QScrollArea()
        scroll_area.setWidget(self.config_type_stack)
        scroll_area.setWidgetResizable(True)  # 允许滚动区域内的部件调整大小
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)  # 根据需要显示垂直滚动条
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)  # 根据需要显示水平滚动条
        
        config_layout.addWidget(scroll_area, 1)  # 添加滚动区域到配置布局，并设置拉伸因子为1，使其占满剩余空间
        
        # 生成配置按钮
        self.generate_btn = QPushButton("生成配置")
        self.generate_btn.clicked.connect(self.generate_config)
        config_layout.addWidget(self.generate_btn)
        
        main_splitter.addWidget(config_panel)
        
        # 右侧预览面板
        preview_panel = QWidget()
        preview_layout = QVBoxLayout(preview_panel)
        
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.highlighter = CommandHighlighter(self.preview_text.document())
        preview_layout.addWidget(self.preview_text)
        
        # 导出和复制按钮
        export_layout = QHBoxLayout()
        self.export_txt_btn = QPushButton("导出TXT")
        self.export_txt_btn.clicked.connect(lambda: self.export_config('txt'))
        export_layout.addWidget(self.export_txt_btn)
        
        self.export_cfg_btn = QPushButton("导出CFG")
        self.export_cfg_btn.clicked.connect(lambda: self.export_config('cfg'))
        export_layout.addWidget(self.export_cfg_btn)
        
        # 添加一键复制命令按钮
        self.copy_cmd_btn = QPushButton("一键复制命令")
        self.copy_cmd_btn.clicked.connect(self.copy_command_to_clipboard)
        export_layout.addWidget(self.copy_cmd_btn)
        
        preview_layout.addLayout(export_layout)
        
        main_splitter.addWidget(preview_panel)
        # 设置分割器手柄样式
        main_splitter.setStyleSheet("QSplitter::handle { background-color: #c0c0c0; width: 5px; height: 5px; }")
        # 设置分割器为左右平分
        main_splitter.setStretchFactor(0, 2)  # 左侧面板占三分之二
        main_splitter.setStretchFactor(1, 1)  # 右侧面板占三分之一
        
        layout.addWidget(main_splitter)
        self.setLayout(layout)
        
        # 根据设备类型加载配置表单
        self.load_config_forms()
    

    
    def load_config_forms(self):
        # 清空现有表单
        for i in reversed(range(self.config_type_stack_layout.count())):
            widget = self.config_type_stack_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()
        
        # 创建标签页选择
        self.config_tabs = QTabWidget()
        self.config_type_stack_layout.addWidget(self.config_tabs)
        
        if self.device_type == "switch":
            self.config_tabs.addTab(self.create_vlan_form(), "基本配置")
        elif self.device_type == "router":
            self.config_tabs.addTab(self.create_basic_interface_vlan_form(), "基础和接口配置")
            self.config_tabs.addTab(self.create_route_dhcp_form(), "路由和DHCP配置")
            self.config_tabs.addTab(self.create_security_nat_form(), "安全和NAT配置")
            self.config_tabs.addTab(self.create_management_form(), "管理配置")
            self.config_tabs.addTab(self.create_advanced_router_form(), "高级配置")
            self.config_tabs.addTab(self.create_ipsec_vpn_form(), "IPSec VPN")
            self.config_tabs.addTab(self.create_vrrp_form(), "VRRP备份")
            self.config_tabs.addTab(self.create_mac_binding_form(), "MAC绑定")
            self.config_tabs.addTab(self.create_security_login_form(), "安全登录")
        elif self.device_type == "firewall":
            self.config_tabs.addTab(self.create_security_policy_form(), "安全策略")
            self.config_tabs.addTab(self.create_zone_policy_form(), "区域间策略")
            self.config_tabs.addTab(self.create_route_form(), "路由配置")
            self.config_tabs.addTab(self.create_port_mapping_form(), "端口映射")
    
    def create_vlan_form(self):
        """创建交换机开局表单，包含13个功能模块"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 设置整体布局的外边距和间距
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # 端口生成模块
        # 端口选择区域
        port_group = QGroupBox("端口生成模块")
        port_layout = QVBoxLayout(port_group)
        port_layout.setContentsMargins(5, 5, 5, 5)
        port_layout.setSpacing(5)
        
        # 生成端口按钮
        generate_ports_btn = QPushButton("生成端口列表")
        generate_ports_btn.clicked.connect(self.generate_interfaces)  # 保留原方法名，只修改UI
        port_layout.addWidget(generate_ports_btn)
        
        # 端口配置表格
        self.port_table = QTableWidget()
        self.port_table.setColumnCount(12)  # 设置为12列
        self.port_table.setRowCount(5)  # 设置为5行
        # 设置每列为自动拉伸，占满整个表格宽度
        self.port_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # 隐藏水平表头
        self.port_table.horizontalHeader().setVisible(False)
        # 设置行高为固定值，确保5行能完全显示
        self.port_table.verticalHeader().setDefaultSectionSize(40)  # 设置每行高度为40px
        # 隐藏垂直表头
        self.port_table.verticalHeader().setVisible(False)
        # 设置表格固定高度，确保底部边框刚好贴合第五行底部（移除了表头高度）
        total_height = (5 * 40) + 2  # 5行×40px + 2px边框
        self.port_table.setFixedHeight(total_height)
        # 设置表格大小策略，宽度占满，高度固定
        self.port_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        port_layout.addWidget(self.port_table)
        
        layout.addWidget(port_group)
        
        # 1. 基础信息配置模块
        basic_info_group = QGroupBox("1. 基础信息配置")
        basic_info_layout = QFormLayout(basic_info_group)
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        basic_info_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        basic_info_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        basic_info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # 设备命名输入框
        self.device_name_edit = QLineEdit()
        self.device_name_edit.setPlaceholderText("例如: Switch-Core")
        # 移除固定宽度，改为自适应拉伸
        basic_info_layout.addRow("设备命名:", self.device_name_edit)
        
        # 创建VLAN输入框
        self.single_vlan_edit = QLineEdit()
        self.single_vlan_edit.setPlaceholderText("格式: 数字+空格+to+数字，例如: 1 to 10")
        # 移除固定宽度，改为自适应拉伸
        basic_info_layout.addRow("创建VLAN:", self.single_vlan_edit)
        
        layout.addWidget(basic_info_group)
        
        # 2. VLAN常用配置-接终端模块
        terminal_vlan_group = QGroupBox("2. VLAN常用配置-接终端")
        terminal_vlan_layout = QVBoxLayout(terminal_vlan_group)
        
        # 接终端配置表格
        self.terminal_vlan_table = QTableWidget(1, 4)
        self.terminal_vlan_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "属于VLAN", "操作"])
        self.terminal_vlan_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.terminal_vlan_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.terminal_vlan_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.terminal_vlan_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.terminal_vlan_table))
            self.terminal_vlan_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.terminal_vlan_table.setCellWidget(row, 1, port_list_label)
            
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row: self.select_vlans(r, self.terminal_vlan_table, 2, False))
            self.terminal_vlan_table.setCellWidget(row, 2, select_vlan_btn)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.terminal_vlan_table, r))
            self.terminal_vlan_table.setCellWidget(row, 3, delete_btn)
        
        terminal_vlan_layout.addWidget(self.terminal_vlan_table)
        
        # 添加一行按钮
        add_terminal_row_btn = QPushButton("添加一行")
        add_terminal_row_btn.clicked.connect(lambda: self.add_terminal_vlan_row())
        terminal_vlan_layout.addWidget(add_terminal_row_btn)
        
        layout.addWidget(terminal_vlan_group)
        
        # 3. VLAN常用配置-接交换机模块
        switch_vlan_group = QGroupBox("3. VLAN常用配置-接交换机")
        switch_vlan_layout = QVBoxLayout(switch_vlan_group)
        
        # 接交换机配置表格
        self.switch_vlan_table = QTableWidget(1, 5)
        self.switch_vlan_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "VLAN选项", "指定VLAN", "操作"])
        self.switch_vlan_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.switch_vlan_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.switch_vlan_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.switch_vlan_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.switch_vlan_table))
            self.switch_vlan_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.switch_vlan_table.setCellWidget(row, 1, port_list_label)
            
            # VLAN选项下拉菜单
            vlan_option_combo = QComboBox()
            vlan_option_combo.addItems(["允许所有vlan通过", "指定vlan通过"])
            # 将下拉菜单存储在字典中，以便后续访问
            if not hasattr(self, 'vlan_option_groups'):
                self.vlan_option_groups = {}
            self.vlan_option_groups[(self.switch_vlan_table, row)] = vlan_option_combo
            self.switch_vlan_table.setCellWidget(row, 2, vlan_option_combo)
            
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.setEnabled(False)  # 初始禁用
            select_vlan_btn.clicked.connect(lambda checked, r=row: self.select_vlans(r, self.switch_vlan_table, 3, True))
            self.switch_vlan_table.setCellWidget(row, 3, select_vlan_btn)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.switch_vlan_table, r))
            self.switch_vlan_table.setCellWidget(row, 4, delete_btn)
            
            # 连接下拉菜单信号，控制VLAN选择按钮的启用状态
            vlan_option_combo.currentIndexChanged.connect(lambda index, btn=select_vlan_btn: btn.setEnabled(index == 1))
        
        switch_vlan_layout.addWidget(self.switch_vlan_table)
        
        # 添加一行按钮
        add_switch_row_btn = QPushButton("添加一行")
        add_switch_row_btn.clicked.connect(lambda: self.add_switch_vlan_row())
        switch_vlan_layout.addWidget(add_switch_row_btn)
        
        layout.addWidget(switch_vlan_group)
        
        # 4. 配置VLAN IP地址模块
        vlan_ip_group = QGroupBox("4. 配置VLAN IP地址")
        vlan_ip_layout = QVBoxLayout(vlan_ip_group)
        
        # VLAN IP配置表格
        self.vlan_ip_table = QTableWidget(1, 5)
        self.vlan_ip_table.setHorizontalHeaderLabels(["vlan号", "IP地址", "子网掩码", "设置为子地址", "操作"])
        self.vlan_ip_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.vlan_ip_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vlan_ip_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.vlan_ip_table.rowCount()):
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row: self.select_vlans(r, self.vlan_ip_table, 0, False))
            self.vlan_ip_table.setCellWidget(row, 0, select_vlan_btn)
            
            # IP地址输入框
            ip_edit = QLineEdit()
            ip_edit.setPlaceholderText("例如: 192.168.10.1")
            self.vlan_ip_table.setCellWidget(row, 1, ip_edit)
            
            # 子网掩码输入框
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            self.vlan_ip_table.setCellWidget(row, 2, mask_edit)
            
            # 设置为子地址复选框
            sub_addr_check = QCheckBox()
            self.vlan_ip_table.setCellWidget(row, 3, sub_addr_check)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.vlan_ip_table, r))
            self.vlan_ip_table.setCellWidget(row, 4, delete_btn)
        
        vlan_ip_layout.addWidget(self.vlan_ip_table)
        
        # 添加一行按钮
        add_vlan_ip_row_btn = QPushButton("添加一行")
        add_vlan_ip_row_btn.clicked.connect(lambda: self.add_vlan_ip_row())
        vlan_ip_layout.addWidget(add_vlan_ip_row_btn)
        
        layout.addWidget(vlan_ip_group)
        
        # 5. 路由配置模块
        route_group = QGroupBox("5. 路由配置")
        route_layout = QVBoxLayout(route_group)
        
        # 启用/禁用开关
        route_switch_layout = QHBoxLayout()
        route_switch_layout.setContentsMargins(0, 0, 0, 5)
        route_switch_layout.setSpacing(10)
        route_switch_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        route_enable_switch = QCheckBox("启用路由配置")
        route_enable_switch.setChecked(False)  # 默认关闭
        route_enable_switch.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        route_switch_layout.addWidget(route_enable_switch)
        route_switch_layout.addStretch()
        route_layout.addLayout(route_switch_layout)
        
        # 路由配置表格 - 使用局部变量保存表格引用
        route_table = QTableWidget(1, 5)
        route_table.setHorizontalHeaderLabels(["目标地址", "子网掩码", "下一跳IP", "优先级", "操作"])
        route_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        route_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        route_table.setMinimumHeight(100)
        
        # 将表格保存到对象属性，以便其他方法访问
        self.route_table = route_table
        
        # 初始状态下根据开关状态设置表格可用性
        route_table.setEnabled(route_enable_switch.isChecked())
        
        # 连接开关状态变化信号到处理函数，使用局部变量route_table
        route_enable_switch.toggled.connect(lambda checked: route_table.setEnabled(checked))
        
        # 设置第一行的编辑器
        for row in range(route_table.rowCount()):
            # 目标地址输入框
            dest_edit = QLineEdit()
            dest_edit.setPlaceholderText("例如: 10.0.0.0")
            route_table.setCellWidget(row, 0, dest_edit)
            
            # 子网掩码输入框
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            route_table.setCellWidget(row, 1, mask_edit)
            
            # 下一跳IP输入框
            next_hop_edit = QLineEdit()
            next_hop_edit.setPlaceholderText("例如: 192.168.1.254")
            route_table.setCellWidget(row, 2, next_hop_edit)
            
            # 优先级输入框
            priority_spin = QSpinBox()
            priority_spin.setRange(0, 255)
            priority_spin.setValue(60)
            route_table.setCellWidget(row, 3, priority_spin)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(route_table, r))
            route_table.setCellWidget(row, 4, delete_btn)
        
        route_layout.addWidget(route_table)
        
        # 添加一行按钮
        add_route_row_btn = QPushButton("添加一行")
        # 直接在按钮的clicked信号中实现添加行的逻辑，使用局部变量route_table
        def add_route_row_internal():
            """内部添加路由行函数，直接访问局部表格"""
            row_count = route_table.rowCount()
            route_table.insertRow(row_count)
            
            # 目标地址输入框
            dest_edit = QLineEdit()
            dest_edit.setPlaceholderText("例如: 10.0.0.0")
            route_table.setCellWidget(row_count, 0, dest_edit)
            
            # 子网掩码输入框
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            route_table.setCellWidget(row_count, 1, mask_edit)
            
            # 下一跳IP输入框
            next_hop_edit = QLineEdit()
            next_hop_edit.setPlaceholderText("例如: 192.168.1.254")
            route_table.setCellWidget(row_count, 2, next_hop_edit)
            
            # 优先级输入框
            priority_spin = QSpinBox()
            priority_spin.setRange(0, 255)
            priority_spin.setValue(60)
            route_table.setCellWidget(row_count, 3, priority_spin)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(route_table, r))
            route_table.setCellWidget(row_count, 4, delete_btn)
            
            # 刷新表格，确保新行可见
            route_table.update()
            route_table.repaint()
        
        add_route_row_btn.clicked.connect(add_route_row_internal)
        route_layout.addWidget(add_route_row_btn)
        
        layout.addWidget(route_group)
        
        # 6. POE配置模块
        poe_group = QGroupBox("6. POE配置")
        poe_layout = QVBoxLayout(poe_group)
        
        # POE配置折叠面板
        self.poe_expander = QCheckBox("启用POE配置")
        poe_layout.addWidget(self.poe_expander)
        
        # POE配置容器
        self.poe_container = QWidget()
        self.poe_container_layout = QVBoxLayout(self.poe_container)
        self.poe_container.setEnabled(False)  # 初始禁用
        
        # POE配置表格
        self.poe_table = QTableWidget(1, 4)
        self.poe_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "POE状态", "操作"])
        self.poe_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.poe_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.poe_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.poe_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.poe_table))
            self.poe_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.poe_table.setCellWidget(row, 1, port_list_label)
            
            # POE状态下拉菜单
            poe_status_combo = QComboBox()
            poe_status_combo.addItems(["开启POE", "关闭POE"])
            poe_status_combo.setCurrentIndex(0)  # 默认开启POE
            self.poe_table.setCellWidget(row, 2, poe_status_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.poe_table, r))
            self.poe_table.setCellWidget(row, 3, delete_btn)
        
        self.poe_container_layout.addWidget(self.poe_table)
        
        # 添加一行按钮
        add_poe_row_btn = QPushButton("添加一行")
        add_poe_row_btn.clicked.connect(lambda: self.add_poe_row())
        self.poe_container_layout.addWidget(add_poe_row_btn)
        
        poe_layout.addWidget(self.poe_container)
        
        # 连接POE配置展开信号
        self.poe_expander.toggled.connect(self.poe_container.setEnabled)
        
        layout.addWidget(poe_group)
        
        # 7. 开启/关闭端口模块
        port_status_group = QGroupBox("7. 开启/关闭端口")
        port_status_layout = QVBoxLayout()  # 创建布局
        port_status_group.setLayout(port_status_layout)  # 将布局设置到组框
        
        # 端口状态配置折叠面板
        self.port_status_expander = QCheckBox("启用开启/关闭端口配置")
        port_status_layout.addWidget(self.port_status_expander)
        
        # 端口状态配置容器
        self.port_status_container = QWidget()
        self.port_status_container_layout = QVBoxLayout(self.port_status_container)
        self.port_status_container.setEnabled(False)  # 初始禁用
        
        # 端口状态配置表格
        self.port_status_table = QTableWidget(1, 4)
        self.port_status_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "端口状态", "操作"])
        self.port_status_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.port_status_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.port_status_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.port_status_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.port_status_table))
            self.port_status_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.port_status_table.setCellWidget(row, 1, port_list_label)
            
            # 端口状态下拉菜单
            port_status_combo = QComboBox()
            port_status_combo.addItems(["关闭这些端口", "开启这些端口"])
            port_status_combo.setCurrentIndex(0)  # 默认关闭端口
            self.port_status_table.setCellWidget(row, 2, port_status_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.port_status_table, r))
            self.port_status_table.setCellWidget(row, 3, delete_btn)
        
        self.port_status_container_layout.addWidget(self.port_status_table)
        
        # 添加一行按钮
        add_port_status_row_btn = QPushButton("添加一行")
        add_port_status_row_btn.clicked.connect(lambda: self.add_port_status_row())
        self.port_status_container_layout.addWidget(add_port_status_row_btn)
        
        port_status_layout.addWidget(self.port_status_container)
        
        # 连接端口状态配置展开信号
        self.port_status_expander.toggled.connect(self.port_status_container.setEnabled)
        
        layout.addWidget(port_status_group)
        
        # 8. 远程管理模块
        remote_mgmt_group = QGroupBox("8. 远程管理")
        remote_mgmt_layout = QVBoxLayout(remote_mgmt_group)
        
        # 远程管理配置折叠面板
        self.remote_mgmt_expander = QCheckBox("启用远程管理配置")
        remote_mgmt_layout.addWidget(self.remote_mgmt_expander)
        
        # 远程管理配置容器
        self.remote_mgmt_container = QWidget()
        self.remote_mgmt_container_layout = QVBoxLayout(self.remote_mgmt_container)
        self.remote_mgmt_container.setEnabled(False)  # 初始禁用
        
        # 管理基本配置
        mgmt_basic_layout = QFormLayout()
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        mgmt_basic_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        mgmt_basic_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        mgmt_basic_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # 管理VLAN
        self.mgmt_vlan_edit = QLineEdit()
        self.mgmt_vlan_edit.setPlaceholderText("例如: 100")
        mgmt_basic_layout.addRow("管理vlan:", self.mgmt_vlan_edit)
        
        # 管理IP
        self.mgmt_ip_edit = QLineEdit()
        self.mgmt_ip_edit.setPlaceholderText("例如: 192.168.100.1")
        mgmt_basic_layout.addRow("IP地址:", self.mgmt_ip_edit)
        
        # 管理掩码
        self.mgmt_mask_edit = QLineEdit()
        self.mgmt_mask_edit.setPlaceholderText("例如: 255.255.255.0")
        self.mgmt_mask_edit.setText("255.255.255.0")
        mgmt_basic_layout.addRow("子网掩码:", self.mgmt_mask_edit)
        
        # 管理网关
        self.mgmt_gateway_edit = QLineEdit()
        self.mgmt_gateway_edit.setPlaceholderText("例如: 192.168.100.254")
        mgmt_basic_layout.addRow("网关:", self.mgmt_gateway_edit)
        
        # 管理用户名
        self.mgmt_username_edit = QLineEdit()
        self.mgmt_username_edit.setPlaceholderText("例如: admin")
        mgmt_basic_layout.addRow("用户名:", self.mgmt_username_edit)
        
        # 管理密码
        self.mgmt_password_edit = QLineEdit()
        self.mgmt_password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.mgmt_password_edit.setPlaceholderText("例如: Huawei@123")
        mgmt_basic_layout.addRow("密码:", self.mgmt_password_edit)
        
        self.remote_mgmt_container_layout.addLayout(mgmt_basic_layout)
        
        # 接PC管理网口/交换机上联口配置
        mgmt_port_group = QGroupBox("接PC管理网口/交换机上联口")
        mgmt_port_layout = QVBoxLayout(mgmt_port_group)
        
        # 管理端口配置表格
        self.mgmt_port_table = QTableWidget(1, 2)
        self.mgmt_port_table.setHorizontalHeaderLabels(["端口", "操作"])
        self.mgmt_port_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.mgmt_port_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.mgmt_port_table.setMinimumHeight(80)
        
        # 设置第一行的编辑器
        for row in range(self.mgmt_port_table.rowCount()):
            # 端口输入框
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 24")
            self.mgmt_port_table.setCellWidget(row, 0, port_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.mgmt_port_table, r))
            self.mgmt_port_table.setCellWidget(row, 1, delete_btn)
        
        mgmt_port_layout.addWidget(self.mgmt_port_table)
        
        # 添加管理端口按钮
        add_mgmt_port_btn = QPushButton("添加一行")
        add_mgmt_port_btn.clicked.connect(lambda: self.add_mgmt_port_row())
        mgmt_port_layout.addWidget(add_mgmt_port_btn)
        
        self.remote_mgmt_container_layout.addWidget(mgmt_port_group)
        
        # 远程访问协议选择
        protocol_layout = QHBoxLayout()
        protocol_layout.addWidget(QLabel("开启远程访问协议:"))
        
        # Telnet复选框
        self.telnet_check = QCheckBox("Telnet")
        protocol_layout.addWidget(self.telnet_check)
        
        # SSH复选框
        self.ssh_check = QCheckBox("SSH")
        self.ssh_check.setChecked(True)
        protocol_layout.addWidget(self.ssh_check)
        
        # Web复选框
        self.web_check = QCheckBox("Web")
        protocol_layout.addWidget(self.web_check)
        
        protocol_layout.addStretch()
        self.remote_mgmt_container_layout.addLayout(protocol_layout)
        
        remote_mgmt_layout.addWidget(self.remote_mgmt_container)
        
        # 连接远程管理展开信号
        self.remote_mgmt_expander.toggled.connect(self.remote_mgmt_container.setEnabled)
        
        layout.addWidget(remote_mgmt_group)
        
        # 9. 防止私接小路由器模块
        anti_router_group = QGroupBox("9. 防止私接小路由器")
        anti_router_layout = QVBoxLayout(anti_router_group)
        
        # 防止私接小路由器折叠面板
        self.anti_router_expander = QCheckBox("启用防止私接小路由器配置")
        anti_router_layout.addWidget(self.anti_router_expander)
        
        # 防止私接小路由器配置容器
        self.anti_router_container = QWidget()
        self.anti_router_container_layout = QVBoxLayout(self.anti_router_container)
        self.anti_router_container.setEnabled(False)  # 初始禁用
        
        # 开启的VLAN
        vlan_layout = QFormLayout()
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        vlan_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        vlan_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        vlan_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.anti_router_vlan_edit = QLineEdit()
        self.anti_router_vlan_edit.setPlaceholderText("格式: 数字+空格+to+数字，例如: 1 to 10")
        vlan_layout.addRow("开启的VLAN:", self.anti_router_vlan_edit)
        self.anti_router_container_layout.addLayout(vlan_layout)
        
        # 信任端口配置
        trust_port_group = QGroupBox("信任端口")
        trust_port_layout = QVBoxLayout(trust_port_group)
        
        # 信任端口配置表格
        self.trust_port_table = QTableWidget(1, 2)
        self.trust_port_table.setHorizontalHeaderLabels(["端口", "操作"])
        self.trust_port_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.trust_port_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.trust_port_table.setMinimumHeight(80)
        
        # 设置第一行的编辑器
        for row in range(self.trust_port_table.rowCount()):
            # 端口输入框
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 24")
            self.trust_port_table.setCellWidget(row, 0, port_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.trust_port_table, r))
            self.trust_port_table.setCellWidget(row, 1, delete_btn)
        
        trust_port_layout.addWidget(self.trust_port_table)
        
        # 增加端口按钮
        add_trust_port_btn = QPushButton("增加端口")
        add_trust_port_btn.clicked.connect(lambda: self.add_trust_port_row())
        trust_port_layout.addWidget(add_trust_port_btn)
        
        self.anti_router_container_layout.addWidget(trust_port_group)
        
        anti_router_layout.addWidget(self.anti_router_container)
        
        # 连接防止私接小路由器展开信号
        self.anti_router_expander.toggled.connect(self.anti_router_container.setEnabled)
        
        layout.addWidget(anti_router_group)
        
        # 10. 端口聚合模块
        lag_group = QGroupBox("10. 端口聚合")
        lag_layout = QVBoxLayout(lag_group)
        
        # 端口聚合折叠面板
        self.lag_expander = QCheckBox("启用端口聚合配置")
        lag_layout.addWidget(self.lag_expander)
        
        # 端口聚合配置容器
        self.lag_container = QWidget()
        self.lag_container_layout = QVBoxLayout(self.lag_container)
        self.lag_container.setEnabled(False)  # 初始禁用
        
        # 聚合组编号
        lag_basic_layout = QFormLayout()
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        lag_basic_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        lag_basic_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        lag_basic_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.lag_id_edit = QLineEdit()
        self.lag_id_edit.setPlaceholderText("例如: 1")
        lag_basic_layout.addRow("聚合组编号:", self.lag_id_edit)
        self.lag_container_layout.addLayout(lag_basic_layout)
        
        # 聚合物理口配置
        lag_interface_group = QGroupBox("聚合物理口")
        lag_interface_layout = QVBoxLayout(lag_interface_group)
        
        # 聚合物理口配置表格
        self.lag_interface_table = QTableWidget(1, 5)
        self.lag_interface_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "聚合口模式", "VLAN选项", "操作"])
        self.lag_interface_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.lag_interface_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.lag_interface_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.lag_interface_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.lag_interface_table))
            self.lag_interface_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.lag_interface_table.setCellWidget(row, 1, port_list_label)
            
            # 聚合口模式选择
            mode_combo = QComboBox()
            mode_combo.addItems(["lacp", "static"])
            self.lag_interface_table.setCellWidget(row, 2, mode_combo)
            
            # VLAN选项下拉菜单
            vlan_option_combo = QComboBox()
            vlan_option_combo.addItems(["允许所有vlan通过", "指定vlan通过"])
            vlan_option_combo.setCurrentIndex(0)  # 默认允许所有vlan通过
            self.lag_interface_table.setCellWidget(row, 3, vlan_option_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.lag_interface_table, r))
            self.lag_interface_table.setCellWidget(row, 4, delete_btn)
        
        lag_interface_layout.addWidget(self.lag_interface_table)
        
        # 增加端口按钮
        add_lag_interface_btn = QPushButton("增加端口")
        add_lag_interface_btn.clicked.connect(lambda: self.add_lag_interface_row())
        lag_interface_layout.addWidget(add_lag_interface_btn)
        
        self.lag_container_layout.addWidget(lag_interface_group)
        

        
        lag_layout.addWidget(self.lag_container)
        
        # 连接端口聚合展开信号
        self.lag_expander.toggled.connect(self.lag_container.setEnabled)
        
        layout.addWidget(lag_group)
        
        # 11. DHCP服务模块
        dhcp_service_group = QGroupBox("11. DHCP服务")
        dhcp_service_layout = QVBoxLayout(dhcp_service_group)
        
        # DHCP服务折叠面板
        self.dhcp_service_expander = QCheckBox("启用DHCP服务配置")
        dhcp_service_layout.addWidget(self.dhcp_service_expander)
        
        # DHCP服务配置容器
        self.dhcp_service_container = QWidget()
        self.dhcp_service_container_layout = QVBoxLayout(self.dhcp_service_container)
        self.dhcp_service_container.setEnabled(False)  # 初始禁用
        
        # DHCP服务配置表格
        self.dhcp_service_table = QTableWidget(1, 9)
        self.dhcp_service_table.setHorizontalHeaderLabels(["地址池名", "网段", "掩码", "网关", "DNS", "不分配", "租期", "调用方式", "操作"])
        self.dhcp_service_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.dhcp_service_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.dhcp_service_table.setMinimumHeight(120)
        
        # 设置第一行的编辑器
        for row in range(self.dhcp_service_table.rowCount()):
            # 地址池名 - 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row: self.select_vlans(r, self.dhcp_service_table, 0, False))
            self.dhcp_service_table.setCellWidget(row, 0, select_vlan_btn)
            
            # 网段
            network_edit = QLineEdit()
            network_edit.setPlaceholderText("例如: 192.168.10.0")
            self.dhcp_service_table.setCellWidget(row, 1, network_edit)
            
            # 掩码
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            self.dhcp_service_table.setCellWidget(row, 2, mask_edit)
            
            # 网关
            gateway_edit = QLineEdit()
            gateway_edit.setPlaceholderText("例如: 192.168.10.1")
            self.dhcp_service_table.setCellWidget(row, 3, gateway_edit)
            
            # DNS
            dns_edit = QLineEdit()
            dns_edit.setPlaceholderText("例如: 8.8.8.8, 114.114.114.114")
            self.dhcp_service_table.setCellWidget(row, 4, dns_edit)
            
            # 不分配
            exclude_edit = QLineEdit()
            exclude_edit.setPlaceholderText("例如: 192.168.10.2 192.168.10.100-150")
            self.dhcp_service_table.setCellWidget(row, 5, exclude_edit)
            
            # 租期
            lease_spin = QSpinBox()
            lease_spin.setRange(1, 365)
            lease_spin.setValue(7)
            self.dhcp_service_table.setCellWidget(row, 6, lease_spin)
            
            # 调用方式下拉菜单
            call_mode_combo = QComboBox()
            call_mode_combo.addItems(["全局调用", "接口调用"])
            call_mode_combo.setCurrentText("全局调用")
            self.dhcp_service_table.setCellWidget(row, 7, call_mode_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.dhcp_service_table, r))
            self.dhcp_service_table.setCellWidget(row, 8, delete_btn)
        
        self.dhcp_service_container_layout.addWidget(self.dhcp_service_table)
        
        # 再添加一个DHCP服务按钮
        add_dhcp_service_btn = QPushButton("再添加一个DHCP服务")
        add_dhcp_service_btn.clicked.connect(self.add_dhcp_service_row)
        self.dhcp_service_container_layout.addWidget(add_dhcp_service_btn)
        
        dhcp_service_layout.addWidget(self.dhcp_service_container)
        
        # 连接DHCP服务展开信号
        self.dhcp_service_expander.toggled.connect(self.dhcp_service_container.setEnabled)
        
        layout.addWidget(dhcp_service_group)
        
        # 12. 防止环路RSTP模块
        rstp_group = QGroupBox("12. 防止环路RSTP")
        rstp_layout = QVBoxLayout(rstp_group)
        
        # RSTP折叠面板
        self.rstp_expander = QCheckBox("启用防止环路RSTP配置")
        rstp_layout.addWidget(self.rstp_expander)
        
        # RSTP配置容器
        self.rstp_container = QWidget()
        self.rstp_container_layout = QVBoxLayout(self.rstp_container)
        self.rstp_container.setEnabled(False)  # 初始禁用
        
        # RSTP优先级
        priority_layout = QHBoxLayout()
        priority_layout.addWidget(QLabel("RSTP优先级:"))
        self.rstp_priority_combo = QComboBox()
        self.rstp_priority_combo.addItems(["4096", "8192", "12288", "16384"])
        self.rstp_priority_combo.setCurrentText("16384")
        priority_layout.addWidget(self.rstp_priority_combo)
        priority_layout.addStretch()
        self.rstp_container_layout.addLayout(priority_layout)
        
        # 边缘端口配置
        edge_port_group = QGroupBox("边缘端口")
        edge_port_layout = QVBoxLayout(edge_port_group)
        
        # 边缘端口配置表格
        self.edge_port_table = QTableWidget(1, 3)
        self.edge_port_table.setHorizontalHeaderLabels(["选择端口", "端口列表", "操作"])
        self.edge_port_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.edge_port_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.edge_port_table.setMinimumHeight(80)
        
        # 设置第一行的编辑器
        for row in range(self.edge_port_table.rowCount()):
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row: self.select_ports(r, self.edge_port_table))
            self.edge_port_table.setCellWidget(row, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.edge_port_table.setCellWidget(row, 1, port_list_label)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.edge_port_table, r))
            self.edge_port_table.setCellWidget(row, 2, delete_btn)
        
        edge_port_layout.addWidget(self.edge_port_table)
        
        # 增加边缘端口按钮
        add_edge_port_btn = QPushButton("增加边缘端口")
        add_edge_port_btn.clicked.connect(lambda: self.add_edge_port_row())
        edge_port_layout.addWidget(add_edge_port_btn)
        
        self.rstp_container_layout.addWidget(edge_port_group)
        
        # 开启bpdu保护
        bpdu_layout = QHBoxLayout()
        self.bpdu_protect_check = QCheckBox("开启bpdu保护")
        bpdu_layout.addWidget(self.bpdu_protect_check)
        bpdu_layout.addStretch()
        self.rstp_container_layout.addLayout(bpdu_layout)
        
        rstp_layout.addWidget(self.rstp_container)
        
        # 连接RSTP展开信号
        self.rstp_expander.toggled.connect(self.rstp_container.setEnabled)
        
        layout.addWidget(rstp_group)
        
        # 13. 增加文字描述模块
        description_group = QGroupBox("13. 增加文字描述")
        description_layout = QVBoxLayout(description_group)
        
        # 文字描述折叠面板
        self.description_expander = QCheckBox("启用文字描述配置")
        description_layout.addWidget(self.description_expander)
        
        # 文字描述配置容器
        self.description_container = QWidget()
        self.description_container_layout = QVBoxLayout(self.description_container)
        self.description_container.setEnabled(False)  # 初始禁用
        
        # 端口描述
        port_desc_group = QGroupBox("端口描述")
        port_desc_layout = QVBoxLayout(port_desc_group)
        
        # 端口描述表格
        self.port_desc_table = QTableWidget(1, 3)
        self.port_desc_table.setHorizontalHeaderLabels(["端口", "描述", "操作"])
        self.port_desc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.port_desc_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.port_desc_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.port_desc_table.rowCount()):
            # 端口
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 1")
            self.port_desc_table.setCellWidget(row, 0, port_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Server Port")
            self.port_desc_table.setCellWidget(row, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.port_desc_table, r))
            self.port_desc_table.setCellWidget(row, 2, delete_btn)
        
        port_desc_layout.addWidget(self.port_desc_table)
        
        # 再添加端口描述按钮
        add_port_desc_btn = QPushButton("再添加端口描述")
        add_port_desc_btn.clicked.connect(self.add_port_desc_row)
        port_desc_layout.addWidget(add_port_desc_btn)
        
        self.description_container_layout.addWidget(port_desc_group)
        
        # vlan描述
        vlan_desc_group = QGroupBox("vlan描述")
        vlan_desc_layout = QVBoxLayout(vlan_desc_group)
        
        # vlan描述表格
        self.vlan_desc_table = QTableWidget(1, 3)
        self.vlan_desc_table.setHorizontalHeaderLabels(["vlan号", "描述", "操作"])
        self.vlan_desc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.vlan_desc_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vlan_desc_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.vlan_desc_table.rowCount()):
            # vlan号
            vlan_edit = QLineEdit()
            vlan_edit.setPlaceholderText("例如: 10")
            self.vlan_desc_table.setCellWidget(row, 0, vlan_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Server VLAN")
            self.vlan_desc_table.setCellWidget(row, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.vlan_desc_table, r))
            self.vlan_desc_table.setCellWidget(row, 2, delete_btn)
        
        vlan_desc_layout.addWidget(self.vlan_desc_table)
        
        # 再添加vlan描述按钮
        add_vlan_desc_btn = QPushButton("再添加vlan描述")
        add_vlan_desc_btn.clicked.connect(self.add_vlan_desc_row)
        vlan_desc_layout.addWidget(add_vlan_desc_btn)
        
        self.description_container_layout.addWidget(vlan_desc_group)
        
        # vlan虚拟接口IP描述
        vlan_ip_desc_group = QGroupBox("vlan虚拟接口IP描述")
        vlan_ip_desc_layout = QVBoxLayout(vlan_ip_desc_group)
        
        # vlan虚拟接口IP描述表格
        self.vlan_ip_desc_table = QTableWidget(1, 3)
        self.vlan_ip_desc_table.setHorizontalHeaderLabels(["vlan号", "描述", "操作"])
        self.vlan_ip_desc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.vlan_ip_desc_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vlan_ip_desc_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        for row in range(self.vlan_ip_desc_table.rowCount()):
            # vlan号
            vlan_edit = QLineEdit()
            vlan_edit.setPlaceholderText("例如: 10")
            self.vlan_ip_desc_table.setCellWidget(row, 0, vlan_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Management VLAN")
            self.vlan_ip_desc_table.setCellWidget(row, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row: self.remove_table_row(self.vlan_ip_desc_table, r))
            self.vlan_ip_desc_table.setCellWidget(row, 2, delete_btn)
        
        vlan_ip_desc_layout.addWidget(self.vlan_ip_desc_table)
        
        # 再添加vlan虚拟接口IP描述按钮
        add_vlan_ip_desc_btn = QPushButton("再添加vlan虚拟接口IP描述")
        add_vlan_ip_desc_btn.clicked.connect(self.add_vlan_ip_desc_row)
        vlan_ip_desc_layout.addWidget(add_vlan_ip_desc_btn)
        
        self.description_container_layout.addWidget(vlan_ip_desc_group)
        
        description_layout.addWidget(self.description_container)
        
        # 连接文字描述展开信号
        self.description_expander.toggled.connect(self.description_container.setEnabled)
        
        layout.addWidget(description_group)
        
        return widget
    

        """创建完整的ACL配置表单，包含基础配置、规则匹配条件、规则操作、生效绑定和状态监控"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 设置整体布局的外边距和间距
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # 一、基础配置区
        basic_group = QGroupBox("基础配置区")
        basic_layout = QGridLayout(basic_group)
        basic_layout.setContentsMargins(5, 5, 5, 5)
        basic_layout.setSpacing(5)
        
        # ACL类型选择
        basic_layout.addWidget(QLabel("ACL类型:"), 0, 0)
        self.acl_type_combo = QComboBox()
        self.acl_type_combo.addItems(["基础 ACL（2000-2999）", "高级 ACL（3000-3999）", "二层 ACL（4000-4999）", "用户自定义 ACL（5000-5999）"])
        self.acl_type_combo.currentIndexChanged.connect(self.on_acl_type_changed)
        basic_layout.addWidget(self.acl_type_combo, 0, 1)
        
        # ACL编号/名称
        basic_layout.addWidget(QLabel("ACL编号/名称:"), 1, 0)
        acl_id_layout = QHBoxLayout()
        self.acl_id_spin = QSpinBox()
        self.acl_id_spin.setRange(1, 9999)
        self.acl_id_spin.setValue(2000)
        acl_id_layout.addWidget(self.acl_id_spin)
        self.acl_name_edit = QLineEdit()
        self.acl_name_edit.setPlaceholderText("自定义名称（可选）")
        acl_id_layout.addWidget(self.acl_name_edit)
        basic_layout.addLayout(acl_id_layout, 1, 1)
        
        # 全局启用/禁用开关
        self.global_enable_switch = QCheckBox("全局启用ACL规则集")
        self.global_enable_switch.setChecked(True)
        basic_layout.addWidget(self.global_enable_switch, 2, 0, 1, 2)
        
        layout.addWidget(basic_group)
        
        # 二、规则匹配条件区
        match_group = QGroupBox("规则匹配条件区")
        match_layout = QVBoxLayout(match_group)
        match_layout.setContentsMargins(0, 0, 0, 0)  # 移除内边距，让表单占满板块
        match_layout.setSpacing(3)  # 减小控件间距
        match_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)  # 设置板块可扩展
        
        # 规则列表 - 移除操作列，改为可拖动排序
        self.acl_rule_table = QTableWidget(1, 9)
        self.acl_rule_table.setHorizontalHeaderLabels(["规则编号", "启用", "源IP", "目标IP", "协议", "源端口", "目标端口", "动作", "描述"])
        
        # 调整每列宽度，确保完整显示表单内容
        column_widths = [
            70,   # 0: 规则编号 - 显示数字，增加宽度确保完整显示
            50,   # 1: 启用 - 复选框，增加宽度确保完整显示
            120,  # 2: 源IP - 显示完整IP地址，如192.168.1.1/32
            120,  # 3: 目标IP - 显示完整IP地址，如192.168.1.1/32
            80,   # 4: 协议 - 下拉选择项，如TCP、UDP等
            80,   # 5: 源端口 - 显示端口号或范围，调整为80px
            80,   # 6: 目标端口 - 显示端口号或范围，调整为80px
            100,  # 7: 动作 - 下拉选择项，如permit、deny、redirect
            75    # 8: 描述 - 可输入较长文本，宽度缩小一半
        ]
        
        for i in range(self.acl_rule_table.columnCount()):
            self.acl_rule_table.setColumnWidth(i, column_widths[i])
        
        # 设置水平表头的大小调整模式为交互调整，允许用户根据需要调整列宽
        self.acl_rule_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        
        # 增加行高，确保内容有足够的显示空间
        self.acl_rule_table.verticalHeader().setDefaultSectionSize(40)
        
        # 确保表格占满可用空间
        self.acl_rule_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.acl_rule_table.setMinimumHeight(250)  # 适当增加最小高度
        self.acl_rule_table.setMaximumHeight(16777215)  # 允许表格无限扩展高度
        # 确保表格有水平滚动条，以便在窗口宽度不足时可以滚动查看所有列
        self.acl_rule_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        # 允许表格在水平方向上滚动
        self.acl_rule_table.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        
        # 启用可拖动排序功能
        self.acl_rule_table.setDragEnabled(True)
        self.acl_rule_table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.acl_rule_table.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.acl_rule_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.acl_rule_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.acl_rule_table.setAlternatingRowColors(True)
        
        # 连接行移动信号，用于更新规则编号
        self.acl_rule_table.model().rowsMoved.connect(self.on_rows_moved)
        
        # 设置第一行的编辑器
        for row in range(self.acl_rule_table.rowCount()):
            # 规则编号
            rule_id_item = QTableWidgetItem(f"{row+1}")
            rule_id_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.acl_rule_table.setItem(row, 0, rule_id_item)
            
            # 启用/禁用开关
            enable_check = QCheckBox()
            enable_check.setChecked(True)
            self.acl_rule_table.setCellWidget(row, 1, enable_check)
            
            # 源IP
            src_ip_edit = QLineEdit()
            src_ip_edit.setPlaceholderText("源IP地址")
            self.acl_rule_table.setCellWidget(row, 2, src_ip_edit)
            
            # 目标IP
            dst_ip_edit = QLineEdit()
            dst_ip_edit.setPlaceholderText("目标IP地址")
            self.acl_rule_table.setCellWidget(row, 3, dst_ip_edit)
            
            # 协议
            protocol_combo = QComboBox()
            protocol_combo.addItems(["IP", "TCP", "UDP", "ICMP"])
            self.acl_rule_table.setCellWidget(row, 4, protocol_combo)
            
            # 源端口
            src_port_edit = QLineEdit()
            src_port_edit.setPlaceholderText("源端口")
            self.acl_rule_table.setCellWidget(row, 5, src_port_edit)
            
            # 目标端口
            dst_port_edit = QLineEdit()
            dst_port_edit.setPlaceholderText("目标端口")
            self.acl_rule_table.setCellWidget(row, 6, dst_port_edit)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny", "redirect"])
            self.acl_rule_table.setCellWidget(row, 7, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("规则描述")
            self.acl_rule_table.setCellWidget(row, 8, desc_edit)
        
        match_layout.addWidget(self.acl_rule_table)
        
        # 规则操作按钮
        rule_action_layout = QHBoxLayout()
        add_rule_btn = QPushButton("添加规则")
        add_rule_btn.clicked.connect(self.add_acl_rule_row)
        rule_action_layout.addWidget(add_rule_btn)
        
        del_rule_btn = QPushButton("删除选中规则")
        del_rule_btn.clicked.connect(self.delete_selected_acl_rules)
        rule_action_layout.addWidget(del_rule_btn)
        
        enable_all_btn = QPushButton("全部启用")
        enable_all_btn.clicked.connect(self.enable_all_acl_rules)
        rule_action_layout.addWidget(enable_all_btn)
        
        disable_all_btn = QPushButton("全部禁用")
        disable_all_btn.clicked.connect(self.disable_all_acl_rules)
        rule_action_layout.addWidget(disable_all_btn)
        
        rule_action_layout.addStretch()
        match_layout.addLayout(rule_action_layout)
        
        # 默认规则配置
        default_rule_layout = QHBoxLayout()
        default_rule_layout.addWidget(QLabel("末尾默认规则:"))
        self.default_rule_combo = QComboBox()
        self.default_rule_combo.addItems(["deny all", "permit all"])
        default_rule_layout.addWidget(self.default_rule_combo)
        default_rule_layout.addStretch()
        match_layout.addLayout(default_rule_layout)
        
        layout.addWidget(match_group)
        
        # 三、生效绑定配置区
        binding_group = QGroupBox("生效绑定配置区")
        binding_layout = QVBoxLayout(binding_group)
        binding_layout.setContentsMargins(5, 5, 5, 5)
        binding_layout.setSpacing(5)
        
        # 接口绑定
        interface_binding_layout = QGridLayout()
        interface_binding_layout.setContentsMargins(0, 0, 0, 0)
        interface_binding_layout.setSpacing(5)
        
        # 绑定目标选择 - 分为选择接口和选择VLAN
        interface_binding_layout.addWidget(QLabel("绑定目标:"), 0, 0)
        
        # 目标显示区域
        self.binding_target_label = QLabel("请选择绑定目标")
        self.binding_target_label.setStyleSheet("border: 1px solid #d0d0d0; padding: 5px; background-color: black; color: green;")
        self.binding_target_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        interface_binding_layout.addWidget(self.binding_target_label, 0, 1)
        
        # 按钮布局
        button_layout = QHBoxLayout()
        
        # 选择接口按钮
        select_interface_btn = QPushButton("选择接口")
        select_interface_btn.clicked.connect(self.select_interface_for_acl)
        button_layout.addWidget(select_interface_btn)
        
        # 选择VLAN按钮
        select_vlan_btn = QPushButton("选择VLAN")
        select_vlan_btn.clicked.connect(self.select_vlan_for_acl)
        button_layout.addWidget(select_vlan_btn)
        
        interface_binding_layout.addLayout(button_layout, 1, 0, 1, 2)
        
        # 流量方向
        interface_binding_layout.addWidget(QLabel("流量方向:"), 2, 0)
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["入方向（inbound）", "出方向（outbound）"])
        interface_binding_layout.addWidget(self.direction_combo, 2, 1)
        
        binding_btn = QPushButton("绑定ACL")
        binding_btn.clicked.connect(self.bind_acl_to_target)
        interface_binding_layout.addWidget(binding_btn, 3, 0, 1, 2)
        
        binding_layout.addLayout(interface_binding_layout)
        
        # 批量绑定
        batch_binding_layout = QHBoxLayout()
        batch_binding_layout.addWidget(QLabel("批量绑定接口:"))
        self.batch_interface_combo = QComboBox()
        
        # 按照VLAN和接口类型组织批量绑定选项
        batch_options = []
        
        # 添加按VLAN批量绑定选项
        if hasattr(self, 'vlan_table'):
            for row in range(self.vlan_table.rowCount()):
                vlan_id_widget = self.vlan_table.cellWidget(row, 0)
                if vlan_id_widget:
                    vlan_id = vlan_id_widget.value()
                    batch_options.append(f"VLAN {vlan_id} 接口")
        
        # 添加按接口类型批量绑定选项
        batch_options.extend(["所有千兆口", "所有百兆口", "所有VLAN接口"])
        
        self.batch_interface_combo.addItems(batch_options)
        
        batch_binding_layout.addWidget(self.batch_interface_combo)
        
        batch_bind_btn = QPushButton("批量绑定")
        batch_bind_btn.clicked.connect(self.batch_bind_acl)
        batch_binding_layout.addWidget(batch_bind_btn)
        batch_binding_layout.addStretch()
        binding_layout.addLayout(batch_binding_layout)
        
        layout.addWidget(binding_group)
        
        # 四、状态监控与辅助区
        monitor_group = QGroupBox("状态监控与辅助区")
        monitor_layout = QVBoxLayout(monitor_group)
        monitor_layout.setContentsMargins(5, 5, 5, 5)  # 减小外边距
        monitor_layout.setSpacing(8)  # 减小组件间距
        
        # 规则状态统计
        stats_layout = QVBoxLayout()
        stats_label = QLabel("规则状态统计")
        stats_label.setStyleSheet("font-weight: bold;")  # 加粗标题，增强上下关系
        stats_layout.addWidget(stats_label)
        
        self.stats_text = QTextEdit()
        self.stats_text.setReadOnly(True)
        self.stats_text.setFixedHeight(70)  # 减小高度，更紧凑
        # 更新规则状态统计
        self.update_acl_stats()
        self.stats_text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        stats_layout.addWidget(self.stats_text)
        
        # 添加分隔线，增强上下关系
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        separator.setFixedHeight(2)
        stats_layout.addWidget(separator)
        
        monitor_layout.addLayout(stats_layout)
        
        # 配置校验工具
        check_layout = QVBoxLayout()
        check_label = QLabel("配置校验工具")
        check_label.setStyleSheet("font-weight: bold;")  # 加粗标题，增强上下关系
        check_layout.addWidget(check_label)
        
        # 按钮采用水平排列，减少垂直空间占用
        buttons_layout = QGridLayout()
        buttons_layout.setSpacing(5)  # 减小按钮间距
        
        conflict_btn = QPushButton("检测规则冲突")
        conflict_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        conflict_btn.clicked.connect(self.check_rule_conflicts)
        buttons_layout.addWidget(conflict_btn, 0, 0)
        
        simulate_btn = QPushButton("模拟匹配测试")
        simulate_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        simulate_btn.clicked.connect(self.simulate_match_test)
        buttons_layout.addWidget(simulate_btn, 0, 1)
        
        backup_btn = QPushButton("导出ACL配置")
        backup_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        backup_btn.clicked.connect(self.export_acl_config)
        buttons_layout.addWidget(backup_btn, 1, 0)
        
        restore_btn = QPushButton("导入ACL配置")
        restore_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        restore_btn.clicked.connect(self.import_acl_config)
        buttons_layout.addWidget(restore_btn, 1, 1)
        
        clear_btn = QPushButton("清除ACL配置")
        clear_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        clear_btn.clicked.connect(self.clear_acl_config)
        buttons_layout.addWidget(clear_btn, 2, 0, 1, 2)
        
        check_layout.addLayout(buttons_layout)
        
        check_layout.setContentsMargins(0, 0, 0, 0)  # 移除内边距，更紧凑
        monitor_layout.addLayout(check_layout)
        
        # 设置组框大小策略，使其紧凑
        monitor_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        layout.addWidget(monitor_group)
        
        return widget
    
    def create_dhcp_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 多DHCP配置区域
        dhcp_group = QGroupBox("DHCP配置")
        dhcp_layout = QVBoxLayout(dhcp_group)
        
        # DHCP列表
        self.dhcp_table = QTableWidget(1, 4)
        self.dhcp_table.setHorizontalHeaderLabels(["DHCP池名称", "网络地址", "子网掩码", "网关地址"])
        self.dhcp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # 设置表格大小策略，允许随布局调整
        self.dhcp_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        # 设置第一行的编辑器
        dhcp_pool_name_edit = QLineEdit()
        self.dhcp_table.setCellWidget(0, 0, dhcp_pool_name_edit)
        
        dhcp_network_edit = QLineEdit()
        dhcp_network_edit.setPlaceholderText("192.168.1.0")
        self.dhcp_table.setCellWidget(0, 1, dhcp_network_edit)
        
        dhcp_mask_edit = QLineEdit()
        dhcp_mask_edit.setPlaceholderText("255.255.255.0")
        self.dhcp_table.setCellWidget(0, 2, dhcp_mask_edit)
        
        dhcp_gateway_edit = QLineEdit()
        dhcp_gateway_edit.setPlaceholderText("192.168.1.1")
        self.dhcp_table.setCellWidget(0, 3, dhcp_gateway_edit)
        
        dhcp_layout.addWidget(self.dhcp_table)
        
        # DHCP操作按钮
        dhcp_button_layout = QHBoxLayout()
        add_dhcp_btn = QPushButton("添加DHCP配置")
        add_dhcp_btn.clicked.connect(self.add_dhcp_row)
        dhcp_button_layout.addWidget(add_dhcp_btn)
        
        remove_dhcp_btn = QPushButton("删除DHCP配置")
        remove_dhcp_btn.clicked.connect(self.remove_dhcp_row)
        dhcp_button_layout.addWidget(remove_dhcp_btn)
        
        dhcp_layout.addLayout(dhcp_button_layout)
        
        layout.addWidget(dhcp_group)
        
        return widget
    
    def create_link_aggregation_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 多链路聚合配置区域
        lag_group = QGroupBox("链路聚合配置")
        lag_layout = QVBoxLayout(lag_group)
        
        # 链路聚合列表 - 添加聚合模式列
        self.lag_table = QTableWidget(1, 4)
        self.lag_table.setHorizontalHeaderLabels(["聚合组ID", "聚合模式", "成员接口", "选择接口"])
        # 设置列宽拉伸模式，使其能随主窗体同步调整
        self.lag_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # 设置表格大小策略，允许随布局调整
        self.lag_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # 设置表格最小高度
        self.lag_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        lag_id_spin = QSpinBox()
        lag_id_spin.setRange(1, 100)
        self.lag_table.setCellWidget(0, 0, lag_id_spin)
        
        # 添加聚合模式选择下拉框
        lag_mode_combo = QComboBox()
        lag_mode_combo.addItems(["lacp", "static"])
        self.lag_table.setCellWidget(0, 1, lag_mode_combo)
        
        lag_interfaces_edit = QLineEdit()
        lag_interfaces_edit.setPlaceholderText("例如: GigabitEthernet0/0/1, GigabitEthernet0/0/2")
        lag_interfaces_edit.setEnabled(False)
        self.lag_table.setCellWidget(0, 2, lag_interfaces_edit)
        
        # 添加选择接口按钮
        select_interface_btn = QPushButton("选择接口")
        select_interface_btn.clicked.connect(lambda: self.select_lag_interfaces(0))
        self.lag_table.setCellWidget(0, 3, select_interface_btn)
        
        lag_layout.addWidget(self.lag_table)
        
        # 链路聚合操作按钮
        lag_button_layout = QHBoxLayout()
        add_lag_btn = QPushButton("添加聚合组")
        add_lag_btn.clicked.connect(self.add_lag_row)
        lag_button_layout.addWidget(add_lag_btn)
        
        remove_lag_btn = QPushButton("删除聚合组")
        remove_lag_btn.clicked.connect(self.remove_lag_row)
        lag_button_layout.addWidget(remove_lag_btn)
        
        lag_layout.addLayout(lag_button_layout)
        
        layout.addWidget(lag_group)
        
        return widget
    
    def create_static_route_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 多静态路由配置区域
        route_group = QGroupBox("静态路由配置")
        route_layout = QVBoxLayout(route_group)
        
        # 静态路由列表
        self.route_table = QTableWidget(1, 3)
        self.route_table.setHorizontalHeaderLabels(["目标网络", "子网掩码", "下一跳地址"])
        self.route_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # 设置表格大小策略，允许随布局调整
        self.route_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # 设置表格最小高度
        self.route_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        route_dest_edit = QLineEdit()
        route_dest_edit.setPlaceholderText("目标网络")
        self.route_table.setCellWidget(0, 0, route_dest_edit)
        
        route_mask_edit = QLineEdit()
        route_mask_edit.setPlaceholderText("子网掩码")
        self.route_table.setCellWidget(0, 1, route_mask_edit)
        
        route_next_hop_edit = QLineEdit()
        route_next_hop_edit.setPlaceholderText("下一跳地址")
        self.route_table.setCellWidget(0, 2, route_next_hop_edit)
        
        route_layout.addWidget(self.route_table)
        
        # 静态路由操作按钮
        route_button_layout = QHBoxLayout()
        add_route_btn = QPushButton("添加静态路由")
        add_route_btn.clicked.connect(self.add_route_row)
        route_button_layout.addWidget(add_route_btn)
        
        remove_route_btn = QPushButton("删除静态路由")
        remove_route_btn.clicked.connect(self.remove_route_row)
        route_button_layout.addWidget(remove_route_btn)
        
        route_layout.addLayout(route_button_layout)
        
        layout.addWidget(route_group)
        
        return widget
    
    def create_ospf_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.ospf_process_id = QSpinBox()
        self.ospf_process_id.setRange(1, 65535)
        layout.addRow("OSPF进程ID:", self.ospf_process_id)
        
        self.ospf_area = QLineEdit()
        self.ospf_area.setPlaceholderText("例如: 0.0.0.0")
        layout.addRow("区域ID:", self.ospf_area)
        
        self.ospf_network = QLineEdit()
        self.ospf_network.setPlaceholderText("例如: 192.168.1.0")
        layout.addRow("网络地址:", self.ospf_network)
        
        self.ospf_wildcard = QLineEdit()
        self.ospf_wildcard.setPlaceholderText("例如: 0.0.0.255")
        layout.addRow("通配符掩码:", self.ospf_wildcard)
        
        return widget
    
    def create_interface_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        # 设置表单标签列宽度固定，字段列自动拉伸
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.interface_name = QLineEdit()
        self.interface_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        layout.addRow("接口名称:", self.interface_name)
        
        self.interface_ip = QLineEdit()
        self.interface_ip.setPlaceholderText("接口IP地址")
        layout.addRow("IP地址:", self.interface_ip)
        
        self.interface_mask = QLineEdit()
        self.interface_mask.setPlaceholderText("255.255.255.0")
        self.interface_mask.setText("255.255.255.0")
        layout.addRow("子网掩码:", self.interface_mask)
        
        return widget
    
    def create_nat_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        self.nat_type = QComboBox()
        self.nat_type.addItems(["static", "dynamic", "pat"])
        layout.addRow("NAT类型:", self.nat_type)
        
        self.nat_internal_ip = QLineEdit()
        self.nat_internal_ip.setPlaceholderText("内部IP地址")
        layout.addRow("内部IP:", self.nat_internal_ip)
        
        self.nat_external_ip = QLineEdit()
        self.nat_external_ip.setPlaceholderText("外部IP地址")
        layout.addRow("外部IP:", self.nat_external_ip)
        
        return widget
    
    def create_security_policy_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        self.policy_name = QLineEdit()
        layout.addRow("策略名称:", self.policy_name)
        
        self.policy_source_zone = QLineEdit()
        layout.addRow("源区域:", self.policy_source_zone)
        
        self.policy_dest_zone = QLineEdit()
        layout.addRow("目标区域:", self.policy_dest_zone)
        
        self.policy_action = QComboBox()
        self.policy_action.addItems(["permit", "deny"])
        layout.addRow("动作:", self.policy_action)
        
        return widget
    
    def create_zone_policy_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        self.zone_source = QLineEdit()
        layout.addRow("源区域:", self.zone_source)
        
        self.zone_dest = QLineEdit()
        layout.addRow("目标区域:", self.zone_dest)
        
        self.zone_policy = QComboBox()
        self.zone_policy.addItems(["permit", "deny", "inspect"])
        layout.addRow("策略:", self.zone_policy)
        
        return widget
    
    def create_route_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        self.fw_route_dest = QLineEdit()
        self.fw_route_dest.setPlaceholderText("目标网络")
        layout.addRow("目标网络:", self.fw_route_dest)
        
        self.fw_route_mask = QLineEdit()
        self.fw_route_mask.setPlaceholderText("255.255.255.0")
        self.fw_route_mask.setText("255.255.255.0")
        layout.addRow("子网掩码:", self.fw_route_mask)
        
        self.fw_route_next_hop = QLineEdit()
        self.fw_route_next_hop.setPlaceholderText("下一跳地址")
        layout.addRow("下一跳地址:", self.fw_route_next_hop)
        
        return widget
    
    def create_port_mapping_form(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        
        self.map_internal_ip = QLineEdit()
        self.map_internal_ip.setPlaceholderText("内部服务器IP")
        layout.addRow("内部IP:", self.map_internal_ip)
        
        self.map_internal_port = QSpinBox()
        self.map_internal_port.setRange(1, 65535)
        layout.addRow("内部端口:", self.map_internal_port)
        
        self.map_external_port = QSpinBox()
        self.map_external_port.setRange(1, 65535)
        layout.addRow("外部端口:", self.map_external_port)
        
        return widget
    
    def create_stp_form(self):
        """创建生成树协议配置表单"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # STP配置区域
        stp_group = QGroupBox("生成树协议配置")
        stp_layout = QVBoxLayout(stp_group)
        
        # 生成树模式选择
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("生成树模式:"))
        self.stp_mode_combo = QComboBox()
        self.stp_mode_combo.addItems(["RSTP", "STP"])
        self.stp_mode_combo.setCurrentText("RSTP")  # 默认使用RSTP
        mode_layout.addWidget(self.stp_mode_combo)
        stp_layout.addLayout(mode_layout)
        
        # 启用/禁用生成树
        self.stp_enable_check = QCheckBox("启用生成树协议")
        self.stp_enable_check.setChecked(True)  # 默认启用
        stp_layout.addWidget(self.stp_enable_check)
        
        layout.addWidget(stp_group)
        
        return widget
    
    def create_management_form(self):
        """创建管理配置表单，包含生成树、管理VLAN、远程登录和Web管理"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        # 设置布局的外边距和间距，减少空白
        layout.setContentsMargins(5, 5, 5, 0)
        layout.setSpacing(5)
        # 设置widget的大小策略，确保高度仅包含内容
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        # 初始化生成树配置参数
        self.stp_mode = "RSTP"
        self.stp_enabled = True
        
        # 管理VLAN配置区域
        management_group = QGroupBox("管理配置")
        management_layout = QVBoxLayout(management_group)
        # 设置组内布局的外边距和间距，最小化空白，特别是底部外边距
        management_layout.setContentsMargins(5, 5, 5, 0)
        management_layout.setSpacing(3)
        # 设置大小策略，确保高度仅包含内容
        management_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        # 管理VLAN ID
        vlan_layout = QHBoxLayout()
        vlan_layout.addWidget(QLabel("管理VLAN ID:"))
        self.management_vlan_id = QSpinBox()
        self.management_vlan_id.setRange(1, 4094)
        self.management_vlan_id.setValue(1)  # 默认VLAN 1
        vlan_layout.addWidget(self.management_vlan_id)
        management_layout.addLayout(vlan_layout)
        
        # 管理IP地址
        ip_layout = QHBoxLayout()
        ip_layout.addWidget(QLabel("管理IP地址:"))
        self.management_ip = QLineEdit()
        self.management_ip.setPlaceholderText("192.168.1.254")
        ip_layout.addWidget(self.management_ip)
        management_layout.addLayout(ip_layout)
        
        # 管理IP子网掩码
        mask_layout = QHBoxLayout()
        mask_layout.addWidget(QLabel("子网掩码:"))
        self.management_mask = QLineEdit()
        self.management_mask.setPlaceholderText("255.255.255.0")
        self.management_mask.setText("255.255.255.0")
        mask_layout.addWidget(self.management_mask)
        management_layout.addLayout(mask_layout)
        
        # 远程登录配置
        login_group = QGroupBox("远程登录配置")
        login_layout = QVBoxLayout(login_group)
        # 设置组内布局的外边距和间距，最小化空白，特别是底部外边距
        login_layout.setContentsMargins(5, 5, 5, 0)
        login_layout.setSpacing(2)
        # 设置大小策略，确保高度仅包含内容
        login_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        # 使用紧凑的水平布局排列远程管理选项
        remote_options_layout = QHBoxLayout()
        remote_options_layout.setContentsMargins(0, 0, 0, 0)
        remote_options_layout.setSpacing(15)
        remote_options_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        # 简化布局，直接将复选框添加到水平布局中
        # Telnet配置
        self.telnet_check = QCheckBox("启用Telnet")
        self.telnet_check.setChecked(True)  # 默认启用Telnet
        remote_options_layout.addWidget(self.telnet_check)
        
        # SSH配置
        self.ssh_check = QCheckBox("启用SSH")
        remote_options_layout.addWidget(self.ssh_check)
        
        # Web管理配置
        self.web_check = QCheckBox("启用Web管理")
        self.web_check.setChecked(True)  # 默认启用Web管理
        remote_options_layout.addWidget(self.web_check)
        
        # 添加伸缩项，将选项靠左排列
        remote_options_layout.addStretch()
        
        # 添加远程管理选项到布局
        login_layout.addLayout(remote_options_layout)
        
        # 用户名和密码配置，使用单行布局
        user_row_layout = QHBoxLayout()
        user_row_layout.setContentsMargins(0, 0, 0, 0)
        user_row_layout.setSpacing(15)
        user_row_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        # 用户名配置 - 左半部分
        username_layout = QHBoxLayout()
        username_layout.setContentsMargins(0, 0, 0, 0)
        username_layout.setSpacing(5)
        username_label = QLabel("用户名:")
        username_label.setFixedWidth(60)
        username_layout.addWidget(username_label)
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("admin")
        self.username_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.username_edit.setFixedHeight(25)  # 设置固定高度
        username_layout.addWidget(self.username_edit)
        user_row_layout.addLayout(username_layout, 1)  # 分配一半空间
        
        # 密码配置 - 右半部分
        password_layout = QHBoxLayout()
        password_layout.setContentsMargins(0, 0, 0, 0)
        password_layout.setSpacing(5)
        password_label = QLabel("密码:")
        password_label.setFixedWidth(60)
        password_layout.addWidget(password_label)
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("admin123")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.password_edit.setFixedHeight(25)  # 设置固定高度
        password_layout.addWidget(self.password_edit)
        user_row_layout.addLayout(password_layout, 1)  # 分配一半空间
        
        # 添加用户名和密码布局到远程登录配置
        login_layout.addLayout(user_row_layout)
        
        # 添加到管理布局
        management_layout.addWidget(login_group)
        layout.addWidget(management_group)
        
        return widget
        
    def create_basic_config_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 基础设备命名与初始化
        basic_group = QGroupBox("基础设备命名与初始化")
        basic_layout = QFormLayout(basic_group)
        
        self.device_name_edit = QLineEdit()
        self.device_name_edit.setPlaceholderText("例如: Router-Core")
        self.device_name_edit.setMinimumWidth(300)  # 加宽输入框
        basic_layout.addRow("设备名称:", self.device_name_edit)
        
        self.console_password_edit = QLineEdit()
        self.console_password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.console_password_edit.setPlaceholderText("例如: Huawei@123")
        basic_layout.addRow("控制台密码:", self.console_password_edit)
        
        layout.addWidget(basic_group)
        
        return widget
        
    def create_basic_interface_vlan_form(self):
        """创建基础和接口VLAN配置表单，合并基础配置、接口配置和VLAN配置"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 基础设备命名与初始化
        basic_group = QGroupBox("基础设备命名与初始化")
        basic_layout = QFormLayout(basic_group)
        
        self.device_name_edit = QLineEdit()
        self.device_name_edit.setPlaceholderText("例如: Router-Core")
        self.device_name_edit.setMinimumWidth(300)  # 加宽输入框
        basic_layout.addRow("设备名称:", self.device_name_edit)
        
        self.console_password_edit = QLineEdit()
        self.console_password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.console_password_edit.setPlaceholderText("例如: Huawei@123")
        basic_layout.addRow("控制台密码:", self.console_password_edit)
        
        layout.addWidget(basic_group)
        
        # 接口配置区域
        interface_group = QGroupBox("接口配置")
        interface_layout = QFormLayout(interface_group)
        
        self.interface_name = QLineEdit()
        self.interface_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        interface_layout.addRow("接口名称:", self.interface_name)
        
        self.interface_ip = QLineEdit()
        self.interface_ip.setPlaceholderText("接口IP地址")
        interface_layout.addRow("IP地址:", self.interface_ip)
        
        self.interface_mask = QLineEdit()
        self.interface_mask.setPlaceholderText("255.255.255.0")
        self.interface_mask.setText("255.255.255.0")
        interface_layout.addRow("子网掩码:", self.interface_mask)
        
        layout.addWidget(interface_group)
        
        # VLAN配置区域
        vlan_group = QGroupBox("VLAN配置")
        vlan_layout = QVBoxLayout(vlan_group)
        
        # VLAN列表
        self.vlan_table = QTableWidget(1, 4)
        self.vlan_table.setHorizontalHeaderLabels(["VLAN ID", "VLAN名称", "IP地址", "子网掩码"])
        self.vlan_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.vlan_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vlan_table.setMinimumHeight(150)
        
        # 设置第一行的编辑器
        vlan_id_spin = QSpinBox()
        vlan_id_spin.setRange(1, 4094)
        self.vlan_table.setCellWidget(0, 0, vlan_id_spin)
        
        vlan_name_edit = QLineEdit()
        self.vlan_table.setCellWidget(0, 1, vlan_name_edit)
        
        vlan_ip_edit = QLineEdit()
        vlan_ip_edit.setPlaceholderText("192.168.1.1")
        self.vlan_table.setCellWidget(0, 2, vlan_ip_edit)
        
        vlan_mask_edit = QLineEdit()
        vlan_mask_edit.setPlaceholderText("255.255.255.0")
        vlan_mask_edit.setText("255.255.255.0")
        self.vlan_table.setCellWidget(0, 3, vlan_mask_edit)
        
        vlan_layout.addWidget(self.vlan_table)
        
        # VLAN操作按钮
        vlan_button_layout = QHBoxLayout()
        add_vlan_btn = QPushButton("添加VLAN")
        add_vlan_btn.clicked.connect(self.add_vlan_row)
        vlan_button_layout.addWidget(add_vlan_btn)
        
        remove_vlan_btn = QPushButton("删除VLAN")
        remove_vlan_btn.clicked.connect(self.remove_vlan_row)
        vlan_button_layout.addWidget(remove_vlan_btn)
        
        vlan_layout.addLayout(vlan_button_layout)
        
        layout.addWidget(vlan_group)
        
        return widget
        
    def create_router_interface_form(self):
        """创建路由器接口和VLAN配置表单，合并接口配置和VLAN配置"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 接口配置区域
        interface_group = QGroupBox("接口配置")
        interface_layout = QFormLayout(interface_group)
        
        self.interface_name = QLineEdit()
        self.interface_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        interface_layout.addRow("接口名称:", self.interface_name)
        
        self.interface_ip = QLineEdit()
        self.interface_ip.setPlaceholderText("接口IP地址")
        interface_layout.addRow("IP地址:", self.interface_ip)
        
        self.interface_mask = QLineEdit()
        self.interface_mask.setPlaceholderText("255.255.255.0")
        self.interface_mask.setText("255.255.255.0")
        interface_layout.addRow("子网掩码:", self.interface_mask)
        
        layout.addWidget(interface_group)
        
        # VLAN配置区域
        vlan_group = QGroupBox("VLAN配置")
        vlan_layout = QVBoxLayout(vlan_group)
        
        # VLAN列表
        self.vlan_table = QTableWidget(1, 4)
        self.vlan_table.setHorizontalHeaderLabels(["VLAN ID", "VLAN名称", "IP地址", "子网掩码"])
        self.vlan_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.vlan_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vlan_table.setMinimumHeight(150)
        
        # 设置第一行的编辑器
        vlan_id_spin = QSpinBox()
        vlan_id_spin.setRange(1, 4094)
        self.vlan_table.setCellWidget(0, 0, vlan_id_spin)
        
        vlan_name_edit = QLineEdit()
        self.vlan_table.setCellWidget(0, 1, vlan_name_edit)
        
        vlan_ip_edit = QLineEdit()
        vlan_ip_edit.setPlaceholderText("192.168.1.1")
        self.vlan_table.setCellWidget(0, 2, vlan_ip_edit)
        
        vlan_mask_edit = QLineEdit()
        vlan_mask_edit.setPlaceholderText("255.255.255.0")
        vlan_mask_edit.setText("255.255.255.0")
        self.vlan_table.setCellWidget(0, 3, vlan_mask_edit)
        
        vlan_layout.addWidget(self.vlan_table)
        
        # VLAN操作按钮
        vlan_button_layout = QHBoxLayout()
        add_vlan_btn = QPushButton("添加VLAN")
        add_vlan_btn.clicked.connect(self.add_vlan_row)
        vlan_button_layout.addWidget(add_vlan_btn)
        
        remove_vlan_btn = QPushButton("删除VLAN")
        remove_vlan_btn.clicked.connect(self.remove_vlan_row)
        vlan_button_layout.addWidget(remove_vlan_btn)
        
        vlan_layout.addLayout(vlan_button_layout)
        
        layout.addWidget(vlan_group)
        
        return widget
        
    def create_ipsec_vpn_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # IPsec VPN配置
        vpn_group = QGroupBox("IPsec VPN配置")
        vpn_layout = QFormLayout(vpn_group)
        
        self.vpn_name_edit = QLineEdit()
        self.vpn_name_edit.setPlaceholderText("例如: vpn_to_branch")
        vpn_layout.addRow("VPN名称:", self.vpn_name_edit)
        
        self.local_ip_edit = QLineEdit()
        self.local_ip_edit.setPlaceholderText("例如: 202.100.1.2")
        vpn_layout.addRow("本地公网IP:", self.local_ip_edit)
        
        self.remote_ip_edit = QLineEdit()
        self.remote_ip_edit.setPlaceholderText("例如: 202.100.2.2")
        vpn_layout.addRow("远程公网IP:", self.remote_ip_edit)
        
        self.pre_shared_key_edit = QLineEdit()
        self.pre_shared_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pre_shared_key_edit.setPlaceholderText("例如: Huawei@123")
        vpn_layout.addRow("预共享密钥:", self.pre_shared_key_edit)
        
        self.local_subnet_edit = QLineEdit()
        self.local_subnet_edit.setPlaceholderText("例如: 192.168.0.0/24")
        vpn_layout.addRow("本地子网:", self.local_subnet_edit)
        
        self.remote_subnet_edit = QLineEdit()
        self.remote_subnet_edit.setPlaceholderText("例如: 172.16.0.0/24")
        vpn_layout.addRow("远程子网:", self.remote_subnet_edit)
        
        layout.addWidget(vpn_group)
        
        return widget
        
    def create_vrrp_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # VRRP虚拟路由冗余
        vrrp_group = QGroupBox("VRRP虚拟路由冗余")
        vrrp_layout = QFormLayout(vrrp_group)
        
        self.vrrp_vrid_spin = QSpinBox()
        self.vrrp_vrid_spin.setRange(1, 255)
        self.vrrp_vrid_spin.setValue(1)
        vrrp_layout.addRow("VRRP组ID:", self.vrrp_vrid_spin)
        
        self.vrrp_virtual_ip_edit = QLineEdit()
        self.vrrp_virtual_ip_edit.setPlaceholderText("例如: 192.168.10.1")
        vrrp_layout.addRow("虚拟IP地址:", self.vrrp_virtual_ip_edit)
        
        self.vrrp_priority_spin = QSpinBox()
        self.vrrp_priority_spin.setRange(1, 254)
        self.vrrp_priority_spin.setValue(100)
        vrrp_layout.addRow("优先级:", self.vrrp_priority_spin)
        
        layout.addWidget(vrrp_group)
        
        return widget
        
    def create_load_balance_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 多WAN负载均衡
        lb_group = QGroupBox("多WAN负载均衡")
        lb_layout = QFormLayout(lb_group)
        
        self.lb_algorithm_combo = QComboBox()
        self.lb_algorithm_combo.addItems(["按带宽分配", "按会话数分配", "按源IP分配"])
        lb_layout.addRow("负载均衡算法:", self.lb_algorithm_combo)
        
        layout.addWidget(lb_group)
        
        return widget
        
    def create_mac_binding_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # MAC地址绑定与过滤
        mac_group = QGroupBox("MAC地址绑定与过滤")
        mac_layout = QVBoxLayout(mac_group)
        
        # MAC绑定列表
        self.mac_binding_table = QTableWidget(1, 2)
        self.mac_binding_table.setHorizontalHeaderLabels(["IP地址", "MAC地址"])
        self.mac_binding_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.mac_binding_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.mac_binding_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        ip_edit = QLineEdit()
        ip_edit.setPlaceholderText("例如: 192.168.1.100")
        self.mac_binding_table.setCellWidget(0, 0, ip_edit)
        
        mac_edit = QLineEdit()
        mac_edit.setPlaceholderText("例如: 00e0-fc12-3456")
        self.mac_binding_table.setCellWidget(0, 1, mac_edit)
        
        mac_layout.addWidget(self.mac_binding_table)
        
        # 操作按钮
        mac_button_layout = QHBoxLayout()
        add_mac_btn = QPushButton("添加MAC绑定")
        add_mac_btn.clicked.connect(self.add_mac_binding_row)
        mac_button_layout.addWidget(add_mac_btn)
        
        remove_mac_btn = QPushButton("删除MAC绑定")
        remove_mac_btn.clicked.connect(self.remove_mac_binding_row)
        mac_button_layout.addWidget(remove_mac_btn)
        
        mac_layout.addLayout(mac_button_layout)
        
        layout.addWidget(mac_group)
        
        return widget
        
    def create_security_login_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 安全登录管控
        security_login_group = QGroupBox("安全登录管控")
        security_login_layout = QVBoxLayout(security_login_group)
        
        self.ssh_enable_check = QCheckBox("启用SSH服务")
        self.ssh_enable_check.setChecked(True)
        security_login_layout.addWidget(self.ssh_enable_check)
        
        self.telnet_disable_check = QCheckBox("禁用Telnet服务")
        self.telnet_disable_check.setChecked(True)
        security_login_layout.addWidget(self.telnet_disable_check)
        
        layout.addWidget(security_login_group)
        
        return widget
        
    def create_qos_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # QoS与高级管控功能模块
        qos_group = QGroupBox("QoS配置")
        qos_layout = QVBoxLayout(qos_group)
        
        # 接口流量限速
        lr_group = QGroupBox("接口流量限速")
        lr_layout = QFormLayout(lr_group)
        
        self.interface_lr_name = QLineEdit()
        self.interface_lr_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        lr_layout.addRow("接口名称:", self.interface_lr_name)
        
        self.lr_cir_spin = QSpinBox()
        self.lr_cir_spin.setRange(1, 1000000)
        self.lr_cir_spin.setValue(10240)
        lr_layout.addRow("CIR (Kbps):", self.lr_cir_spin)
        
        self.lr_cbs_spin = QSpinBox()
        self.lr_cbs_spin.setRange(1, 10000000)
        self.lr_cbs_spin.setValue(153600)
        lr_layout.addRow("CBS (Bytes):", self.lr_cbs_spin)
        
        qos_layout.addWidget(lr_group)
        
        layout.addWidget(qos_group)
        
        return widget
        
    def create_ipv6_form(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # IPv6基础配置
        ipv6_group = QGroupBox("IPv6基础配置")
        ipv6_layout = QFormLayout(ipv6_group)
        
        self.ipv6_interface_name = QLineEdit()
        self.ipv6_interface_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        ipv6_layout.addRow("接口名称:", self.ipv6_interface_name)
        
        self.ipv6_address_edit = QLineEdit()
        self.ipv6_address_edit.setPlaceholderText("例如: 2001:db8:1::1/64")
        ipv6_layout.addRow("IPv6地址:", self.ipv6_address_edit)
        
        self.ipv6_dhcp_check = QCheckBox("启用IPv6 DHCP")
        ipv6_layout.addRow(self.ipv6_dhcp_check)
        
        layout.addWidget(ipv6_group)
        
        return widget
        
    def create_route_dhcp_form(self):
        """创建路由和DHCP配置表单，合并静态路由、OSPF动态路由和DHCP配置"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 静态路由配置区域
        static_route_group = QGroupBox("静态路由配置")
        static_route_layout = QVBoxLayout(static_route_group)
        
        # 静态路由列表
        self.route_table = QTableWidget(1, 3)
        self.route_table.setHorizontalHeaderLabels(["目标网络", "子网掩码", "下一跳地址"])
        self.route_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.route_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.route_table.setMinimumHeight(100)
        
        # 设置第一行的编辑器
        route_dest_edit = QLineEdit()
        route_dest_edit.setPlaceholderText("目标网络")
        self.route_table.setCellWidget(0, 0, route_dest_edit)
        
        route_mask_edit = QLineEdit()
        route_mask_edit.setPlaceholderText("子网掩码")
        self.route_table.setCellWidget(0, 1, route_mask_edit)
        
        route_next_hop_edit = QLineEdit()
        route_next_hop_edit.setPlaceholderText("下一跳地址")
        self.route_table.setCellWidget(0, 2, route_next_hop_edit)
        
        static_route_layout.addWidget(self.route_table)
        
        # 静态路由操作按钮
        route_button_layout = QHBoxLayout()
        add_route_btn = QPushButton("添加静态路由")
        add_route_btn.clicked.connect(self.add_route_row)
        route_button_layout.addWidget(add_route_btn)
        
        remove_route_btn = QPushButton("删除静态路由")
        remove_route_btn.clicked.connect(self.remove_route_row)
        route_button_layout.addWidget(remove_route_btn)
        
        static_route_layout.addLayout(route_button_layout)
        
        layout.addWidget(static_route_group)
        
        # OSPF动态路由配置区域
        ospf_group = QGroupBox("OSPF动态路由")
        ospf_layout = QFormLayout(ospf_group)
        
        self.ospf_process_id = QSpinBox()
        self.ospf_process_id.setRange(1, 65535)
        ospf_layout.addRow("OSPF进程ID:", self.ospf_process_id)
        
        self.ospf_area = QLineEdit()
        self.ospf_area.setPlaceholderText("例如: 0.0.0.0")
        ospf_layout.addRow("区域ID:", self.ospf_area)
        
        self.ospf_network = QLineEdit()
        self.ospf_network.setPlaceholderText("例如: 192.168.1.0")
        ospf_layout.addRow("网络地址:", self.ospf_network)
        
        self.ospf_wildcard = QLineEdit()
        self.ospf_wildcard.setPlaceholderText("例如: 0.0.0.255")
        ospf_layout.addRow("通配符掩码:", self.ospf_wildcard)
        
        layout.addWidget(ospf_group)
        
        # DHCP配置区域
        dhcp_group = QGroupBox("DHCP服务器配置")
        dhcp_layout = QVBoxLayout(dhcp_group)
        
        # DHCP列表
        self.dhcp_table = QTableWidget(1, 6)
        self.dhcp_table.setHorizontalHeaderLabels(["DHCP池名称", "网络地址", "子网掩码", "网关地址", "DNS服务器", "IP租期(天)"])
        self.dhcp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.dhcp_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.dhcp_table.setMinimumHeight(150)
        
        # 设置第一行的编辑器
        dhcp_pool_name_edit = QLineEdit()
        self.dhcp_table.setCellWidget(0, 0, dhcp_pool_name_edit)
        
        dhcp_network_edit = QLineEdit()
        dhcp_network_edit.setPlaceholderText("192.168.1.0")
        self.dhcp_table.setCellWidget(0, 1, dhcp_network_edit)
        
        dhcp_mask_edit = QLineEdit()
        dhcp_mask_edit.setPlaceholderText("255.255.255.0")
        dhcp_mask_edit.setText("255.255.255.0")
        self.dhcp_table.setCellWidget(0, 2, dhcp_mask_edit)
        
        dhcp_gateway_edit = QLineEdit()
        dhcp_gateway_edit.setPlaceholderText("192.168.1.1")
        self.dhcp_table.setCellWidget(0, 3, dhcp_gateway_edit)
        
        dhcp_dns_edit = QLineEdit()
        dhcp_dns_edit.setPlaceholderText("8.8.8.8, 114.114.114.114")
        self.dhcp_table.setCellWidget(0, 4, dhcp_dns_edit)
        
        dhcp_lease_spin = QSpinBox()
        dhcp_lease_spin.setRange(1, 365)
        dhcp_lease_spin.setValue(7)  # 默认租期7天
        self.dhcp_table.setCellWidget(0, 5, dhcp_lease_spin)
        
        dhcp_layout.addWidget(self.dhcp_table)
        
        # DHCP操作按钮
        dhcp_button_layout = QHBoxLayout()
        add_dhcp_btn = QPushButton("添加DHCP配置")
        add_dhcp_btn.clicked.connect(self.add_dhcp_row)
        dhcp_button_layout.addWidget(add_dhcp_btn)
        
        remove_dhcp_btn = QPushButton("删除DHCP配置")
        remove_dhcp_btn.clicked.connect(self.remove_dhcp_row)
        dhcp_button_layout.addWidget(remove_dhcp_btn)
        
        dhcp_layout.addLayout(dhcp_button_layout)
        
        layout.addWidget(dhcp_group)
        
        return widget
        
    def create_security_nat_form(self):
        """创建安全和NAT配置表单，合并ACL配置、安全登录和NAT配置"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # ACL配置区域
        acl_group = QGroupBox("ACL配置")
        acl_layout = QVBoxLayout(acl_group)
        
        # ACL类型选择
        acl_type_layout = QHBoxLayout()
        acl_type_layout.addWidget(QLabel("ACL类型:"))
        self.acl_type_combo = QComboBox()
        self.acl_type_combo.addItems(["基础 ACL（2000-2999）", "高级 ACL（3000-3999）", "二层 ACL（4000-4999）", "用户自定义 ACL（5000-5999）"])
        self.acl_type_combo.currentIndexChanged.connect(self.on_acl_type_changed)
        acl_type_layout.addWidget(self.acl_type_combo)
        acl_layout.addLayout(acl_type_layout)
        
        # ACL编号/名称
        acl_id_layout = QHBoxLayout()
        acl_id_layout.addWidget(QLabel("ACL编号/名称:"))
        self.acl_id_spin = QSpinBox()
        self.acl_id_spin.setRange(1, 9999)
        self.acl_id_spin.setValue(2000)
        acl_id_layout.addWidget(self.acl_id_spin)
        self.acl_name_edit = QLineEdit()
        self.acl_name_edit.setPlaceholderText("自定义名称（可选）")
        acl_id_layout.addWidget(self.acl_name_edit)
        acl_layout.addLayout(acl_id_layout)
        
        # 全局启用/禁用开关
        self.global_enable_switch = QCheckBox("全局启用ACL规则集")
        self.global_enable_switch.setChecked(True)
        acl_layout.addWidget(self.global_enable_switch)
        
        # ACL规则列表
        self.acl_rule_table = QTableWidget(1, 9)
        self.acl_rule_table.setHorizontalHeaderLabels(["规则编号", "启用", "源IP", "目标IP", "协议", "源端口", "目标端口", "动作", "描述"])
        self.acl_rule_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.acl_rule_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.acl_rule_table.setMinimumHeight(200)
        
        # 设置第一行的编辑器
        for row in range(self.acl_rule_table.rowCount()):
            # 规则编号
            rule_id_item = QTableWidgetItem(f"{row+1}")
            rule_id_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.acl_rule_table.setItem(row, 0, rule_id_item)
            
            # 启用/禁用开关
            enable_check = QCheckBox()
            enable_check.setChecked(True)
            self.acl_rule_table.setCellWidget(row, 1, enable_check)
            
            # 源IP
            src_ip_edit = QLineEdit()
            src_ip_edit.setPlaceholderText("源IP地址")
            self.acl_rule_table.setCellWidget(row, 2, src_ip_edit)
            
            # 目标IP
            dst_ip_edit = QLineEdit()
            dst_ip_edit.setPlaceholderText("目标IP地址")
            self.acl_rule_table.setCellWidget(row, 3, dst_ip_edit)
            
            # 协议
            protocol_combo = QComboBox()
            protocol_combo.addItems(["IP", "TCP", "UDP", "ICMP"])
            self.acl_rule_table.setCellWidget(row, 4, protocol_combo)
            
            # 源端口
            src_port_edit = QLineEdit()
            src_port_edit.setPlaceholderText("源端口")
            self.acl_rule_table.setCellWidget(row, 5, src_port_edit)
            
            # 目标端口
            dst_port_edit = QLineEdit()
            dst_port_edit.setPlaceholderText("目标端口")
            self.acl_rule_table.setCellWidget(row, 6, dst_port_edit)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny"])
            self.acl_rule_table.setCellWidget(row, 7, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("描述")
            self.acl_rule_table.setCellWidget(row, 8, desc_edit)
        
        acl_layout.addWidget(self.acl_rule_table)
        
        # ACL操作按钮
        acl_button_layout = QHBoxLayout()
        add_acl_rule_btn = QPushButton("添加规则")
        add_acl_rule_btn.clicked.connect(lambda: self.add_acl_rule_row())
        acl_button_layout.addWidget(add_acl_rule_btn)
        
        remove_acl_rule_btn = QPushButton("删除规则")
        remove_acl_rule_btn.clicked.connect(self.remove_acl_rule_row)
        acl_button_layout.addWidget(remove_acl_rule_btn)
        
        acl_layout.addLayout(acl_button_layout)
        
        layout.addWidget(acl_group)
        
        # NAT配置区域
        nat_group = QGroupBox("NAT配置")
        nat_layout = QFormLayout(nat_group)
        
        self.nat_type = QComboBox()
        self.nat_type.addItems(["static", "dynamic", "pat"])
        nat_layout.addRow("NAT类型:", self.nat_type)
        
        self.nat_internal_ip = QLineEdit()
        self.nat_internal_ip.setPlaceholderText("内部IP")
        nat_layout.addRow("内部IP:", self.nat_internal_ip)
        
        self.nat_external_ip = QLineEdit()
        self.nat_external_ip.setPlaceholderText("外部IP")
        nat_layout.addRow("外部IP:", self.nat_external_ip)
        
        layout.addWidget(nat_group)
        
        return widget
        
    def create_advanced_router_form(self):
        """创建高级路由器配置表单，合并链路聚合、IPsec VPN、VRRP、多WAN负载均衡和QoS配置"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 链路聚合配置区域
        lag_group = QGroupBox("链路聚合配置")
        lag_layout = QVBoxLayout(lag_group)
        
        # 链路聚合列表
        self.lag_table = QTableWidget(1, 4)
        self.lag_table.setHorizontalHeaderLabels(["聚合组ID", "聚合模式", "成员接口", "选择接口"])
        self.lag_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.lag_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.lag_table.setMinimumHeight(120)
        
        # 设置第一行的编辑器
        lag_id_spin = QSpinBox()
        lag_id_spin.setRange(1, 100)
        self.lag_table.setCellWidget(0, 0, lag_id_spin)
        
        lag_mode_combo = QComboBox()
        lag_mode_combo.addItems(["lacp", "static"])
        self.lag_table.setCellWidget(0, 1, lag_mode_combo)
        
        lag_interfaces_edit = QLineEdit()
        lag_interfaces_edit.setPlaceholderText("例如: GigabitEthernet0/0/1, GigabitEthernet0/0/2")
        lag_interfaces_edit.setEnabled(False)
        self.lag_table.setCellWidget(0, 2, lag_interfaces_edit)
        
        # 添加选择接口按钮
        select_interface_btn = QPushButton("选择接口")
        select_interface_btn.clicked.connect(lambda: self.select_lag_interfaces(0))
        self.lag_table.setCellWidget(0, 3, select_interface_btn)
        
        lag_layout.addWidget(self.lag_table)
        
        # 链路聚合操作按钮
        lag_button_layout = QHBoxLayout()
        add_lag_btn = QPushButton("添加聚合组")
        add_lag_btn.clicked.connect(self.add_lag_row)
        lag_button_layout.addWidget(add_lag_btn)
        
        remove_lag_btn = QPushButton("删除聚合组")
        remove_lag_btn.clicked.connect(self.remove_lag_row)
        lag_button_layout.addWidget(remove_lag_btn)
        
        lag_layout.addLayout(lag_button_layout)
        
        layout.addWidget(lag_group)
        
        # QoS配置区域
        qos_group = QGroupBox("QoS配置")
        qos_layout = QVBoxLayout(qos_group)
        
        # 接口流量限速
        lr_group = QGroupBox("接口流量限速")
        lr_layout = QFormLayout(lr_group)
        
        self.interface_lr_name = QLineEdit()
        self.interface_lr_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        lr_layout.addRow("接口名称:", self.interface_lr_name)
        
        self.lr_cir_spin = QSpinBox()
        self.lr_cir_spin.setRange(1, 1000000)
        self.lr_cir_spin.setValue(10240)
        lr_layout.addRow("CIR (Kbps):", self.lr_cir_spin)
        
        self.lr_cbs_spin = QSpinBox()
        self.lr_cbs_spin.setRange(1, 10000000)
        self.lr_cbs_spin.setValue(153600)
        lr_layout.addRow("CBS (Bytes):", self.lr_cbs_spin)
        
        qos_layout.addWidget(lr_group)
        
        layout.addWidget(qos_group)
        
        # IPv6配置区域
        ipv6_group = QGroupBox("IPv6配置")
        ipv6_layout = QFormLayout(ipv6_group)
        
        self.ipv6_interface_name = QLineEdit()
        self.ipv6_interface_name.setPlaceholderText("例如: GigabitEthernet0/0/1")
        ipv6_layout.addRow("接口名称:", self.ipv6_interface_name)
        
        self.ipv6_address_edit = QLineEdit()
        self.ipv6_address_edit.setPlaceholderText("例如: 2001:db8:1::1/64")
        ipv6_layout.addRow("IPv6地址:", self.ipv6_address_edit)
        
        self.ipv6_dhcp_check = QCheckBox("启用IPv6 DHCP")
        ipv6_layout.addRow(self.ipv6_dhcp_check)
        
        layout.addWidget(ipv6_group)
        
        return widget
        
    def optimize_config_commands(self, commands):
        """优化整理配置命令，去除重复命令，保持逻辑顺序"""
        if not commands:
            return commands
        
        # 去除空行和注释行，同时记录原始命令的顺序信息
        processed_commands = []
        command_set = set()  # 用于快速检查命令是否已存在
        
        # 第一次遍历：处理每个命令行
        for cmd in commands:
            cmd = cmd.strip()
            if not cmd:  # 跳过空行
                continue
            if cmd.startswith('#'):  # 保留注释行，但不进行去重
                processed_commands.append(cmd)
                continue
            
            # 对于实际配置命令，检查是否已存在
            if cmd not in command_set:
                command_set.add(cmd)
                processed_commands.append(cmd)
        
        # 第二次遍历：对命令进行分组和排序
        # 按功能分组：系统视图命令、接口命令、VLAN命令、其他命令
        sys_view_cmds = []
        interface_cmds = []
        vlan_cmds = []
        other_cmds = []
        save_cmds = []
        
        # 收集命令到不同组
        for cmd in processed_commands:
            if cmd.startswith('<'):  # 设备视图命令，如 <Switch> system-view
                sys_view_cmds.append(cmd)
            elif cmd.startswith('['):  # 配置模式命令
                if 'interface' in cmd and 'description' not in cmd:  # 接口配置命令（但不包括description）
                    interface_cmds.append(cmd)
                elif 'vlan' in cmd and 'vlanif' not in cmd.lower():  # VLAN配置命令（但不包括Vlanif接口）
                    vlan_cmds.append(cmd)
                elif 'save' in cmd:  # 保存配置命令
                    save_cmds.append(cmd)
                else:
                    other_cmds.append(cmd)
            else:  # 注释或其他命令
                other_cmds.append(cmd)
        
        # 合并分组后的命令
        optimized_commands = []
        
        # 添加系统视图命令
        if sys_view_cmds:
            optimized_commands.extend(sys_view_cmds)
            optimized_commands.append("")
        
        # 添加VLAN命令
        if vlan_cmds:
            optimized_commands.append("# VLAN配置")
            optimized_commands.extend(vlan_cmds)
            optimized_commands.append("")
        
        # 添加接口命令
        if interface_cmds:
            optimized_commands.append("# 接口配置")
            optimized_commands.extend(interface_cmds)
            optimized_commands.append("")
        
        # 添加其他命令
        if other_cmds:
            optimized_commands.append("# 其他配置")
            optimized_commands.extend(other_cmds)
            optimized_commands.append("")
        
        # 添加保存配置命令
        if save_cmds:
            optimized_commands.extend(save_cmds)
        
        # 去除末尾的空行
        while optimized_commands and not optimized_commands[-1]:
            optimized_commands.pop()
        
        return optimized_commands
    
    def generate_config(self):
        brand = self.brand_combo.currentText().lower()
        config_type_display = self.config_tabs.tabText(self.config_tabs.currentIndex())
        
        # 配置类型映射：将UI显示名称映射到模板字典中的键
        config_type_map = {
            "VLAN和DHCP配置": "vlan",
            "VLAN配置": "vlan",
            "ACL配置": "acl",
            "DHCP配置": "dhcp",
            "链路聚合": "link_aggregation",
            "静态路由": "static_route",
            "OSPF动态路由": "ospf",
            "接口配置": "interface",
            "NAT配置": "nat",
            "安全策略": "security_policy",
            "区域间策略": "zone_policy",
            "路由配置": "route",
            "端口映射": "port_mapping",
            "生成树协议配置": "stp",
            "管理配置": "management",
            "基础设备命名与初始化": "basic_config",
            "IPsec VPN": "ipsec_vpn",
            "VRRP冗余": "vrrp",
            "多WAN负载均衡": "load_balance",
            "MAC绑定": "mac_binding",
            "安全登录": "security_login",
            "QoS配置": "qos",
            "IPv6配置": "ipv6",
            "基本配置": "vlan",  # 添加基本配置映射
            # 路由器配置标签页映射
            "基础和接口配置": "interface",
            "路由和DHCP配置": "static_route",
            "安全和NAT配置": "nat",
            "高级配置": "interface",
            "IPSec VPN": "ipsec_vpn",
            "VRRP备份": "vrrp",
            "MAC绑定": "mac_binding",
            "安全登录": "security_login"
        }
        
        # 处理交换机开局配置（合并所有13个功能模块）
        if config_type_display == "VLAN和DHCP配置" or config_type_display == "交换机开局" or config_type_display == "基本配置":
            try:
                # 获取所有功能模块的参数
                all_params = self.get_config_params("VLAN和DHCP配置")
                
                # 生成配置头部信息
                config_parts = []
                import datetime
                now = datetime.datetime.now()
                config_parts.append(f"# 生成时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")
                config_parts.append(f"# 设备类型: {self.device_type}")
                config_parts.append(f"# 品牌: {self.brand_combo.currentText()}")
                config_parts.append(f"# 配置类型: 综合配置（VLAN+DHCP+静态路由）")
                config_parts.append("")
                
                # 进入系统视图
                config_parts.append(f"# 进入系统视图")
                config_parts.append(f"system-view")
                config_parts.append("")
                
                # 设置默认设备名称
                device_name = all_params.get('basic_info', {}).get('device_name', 'Switch')
                if all_params.get('basic_info', {}).get('device_name'):
                    config_parts.append(f"# 基础信息配置")
                    config_parts.append(f"sysname {device_name}")
                    config_parts.append("")
                
                # 2. 生成VLAN配置
                if all_params.get('vlans') or all_params.get('continuous_vlans'):
                    # 移除interface_configs参数，避免生成不必要的物理接口配置
                    vlan_params = all_params.copy()
                    if 'interface_configs' in vlan_params:
                        del vlan_params['interface_configs']
                    vlan_config = self.config_generator.generate_config(brand, self.device_type, "vlan", vlan_params)
                    # 移除重复的系统视图命令
                    vlan_lines = vlan_config.split('\n')
                    filtered_vlan_lines = [line for line in vlan_lines if "system-view" not in line]
                    config_parts.append('\n'.join(filtered_vlan_lines))
                    config_parts.append("")
                
                # 3. 生成VLAN常用配置-接终端（access口配置）
                if all_params.get('terminal_vlan_configs'):
                    config_parts.append(f"# VLAN常用配置-接终端（access口配置）")
                    for config in all_params['terminal_vlan_configs']:
                        if config.get('ports') and config.get('vlan'):
                            ports = config['ports'].split(',')
                            for port in ports:
                                port = port.strip()
                                config_parts.append(f"interface {port}")
                                config_parts.append(f"port link-type access")
                                config_parts.append(f"port default vlan {config['vlan']}")
                                config_parts.append(f"undo shutdown")
                                config_parts.append(f"quit")
                    config_parts.append("")
                
                # 4. 生成VLAN常用配置-接交换机（trunk口配置）
                if all_params.get('switch_vlan_configs'):
                    config_parts.append(f"# VLAN常用配置-接交换机（trunk口配置）")
                    for config in all_params['switch_vlan_configs']:
                        if config.get('ports'):
                            ports = config['ports'].split(',')
                            for port in ports:
                                port = port.strip()
                                config_parts.append(f"interface {port}")
                                config_parts.append(f"port link-type trunk")
                                if config.get('vlan_option') == "specific" and config.get('specific_vlans'):
                                    config_parts.append(f"port trunk allow-pass vlan {config['specific_vlans']}")
                                else:
                                    config_parts.append(f"port trunk allow-pass vlan all")
                                config_parts.append(f"undo shutdown")
                                config_parts.append(f"quit")
                    config_parts.append("")
                
                # 5. 生成配置VLAN IP地址
                if all_params.get('vlan_ip_configs'):
                    config_parts.append(f"# 配置VLAN IP地址")
                    for config in all_params['vlan_ip_configs']:
                        if config.get('vlan_id') and config.get('ip') and config.get('mask'):
                            config_parts.append(f"interface Vlanif {config['vlan_id']}")
                            config_parts.append(f"ip address {config['ip']} {config['mask']}")
                            config_parts.append(f"undo shutdown")
                            config_parts.append(f"quit")
                    config_parts.append("")
                
                # 6. 生成配置静态路由
                if all_params.get('route_configs'):
                    config_parts.append(f"# 配置静态路由")
                    for config in all_params['route_configs']:
                        if config.get('dest') and config.get('mask') and config.get('next_hop'):
                            config_parts.append(f"ip route-static {config['dest']} {config['mask']} {config['next_hop']}")
                    config_parts.append("")
                
                # 7. 生成POE配置
                if all_params.get('poe_configs'):
                    config_parts.append(f"# POE配置")
                    for config in all_params['poe_configs']:
                        if config.get('ports'):
                            ports = config['ports'].split(',')
                            for port in ports:
                                port = port.strip()
                                config_parts.append(f"interface {port}")
                                config_parts.append(f"poe {config['status']}")
                                config_parts.append(f"quit")
                    config_parts.append("")
                
                # 8. 生成开启/关闭端口配置
                if all_params.get('port_status_configs'):
                    config_parts.append(f"# 开启/关闭端口配置")
                    for config in all_params['port_status_configs']:
                        if config.get('ports'):
                            ports = config['ports'].split(',')
                            for port in ports:
                                port = port.strip()
                                config_parts.append(f"interface {port}")
                                config_parts.append(f"{config['status']}")
                                config_parts.append(f"quit")
                    config_parts.append("")
                
                # 9. 生成远程管理配置
                if all_params.get('remote_mgmt_config'):
                    remote_config = all_params['remote_mgmt_config']
                    if remote_config:
                        # 直接生成远程管理配置命令，去掉设备名前缀
                        config_parts.append(f"# 远程管理配置")
                        if remote_config.get('mgmt_vlan'):
                            config_parts.append(f"vlan {remote_config['mgmt_vlan']}")
                            config_parts.append(f"quit")
                        if remote_config.get('mgmt_ip') and remote_config.get('mgmt_mask'):
                            config_parts.append(f"interface Vlanif {remote_config.get('mgmt_vlan', '1')}")
                            config_parts.append(f"ip address {remote_config['mgmt_ip']} {remote_config['mgmt_mask']}")
                            if remote_config.get('mgmt_gateway'):
                                config_parts.append(f"ip route-static 0.0.0.0 0.0.0.0 {remote_config['mgmt_gateway']}")
                            config_parts.append(f"quit")
                        config_parts.append("")
                
                # 10. 生成防止私接小路由器配置
                if all_params.get('anti_router_config'):
                    anti_config = all_params['anti_router_config']
                    if anti_config:
                        config_parts.append(f"# 防止私接小路由器配置")
                        # 这里可以根据需要添加具体的配置命令
                        if anti_config.get('enabled_vlans'):
                            config_parts.append(f"vlan {anti_config['enabled_vlans']}")
                            config_parts.append(f"quit")
                        if anti_config.get('trust_ports'):
                            for port in anti_config['trust_ports']:
                                config_parts.append(f"interface {port}")
                                config_parts.append(f"port-security enable")
                                config_parts.append(f"quit")
                    config_parts.append("")
                
                # 11. 生成端口聚合配置
                if all_params.get('lag_configs'):
                    config_parts.append(f"# 端口聚合配置")
                    for lag in all_params['lag_configs']:
                        lag_id = lag.get('lag_id', '')
                        lag_mode = lag.get('mode', 'lacp')
                        if lag_id:
                            # 创建聚合组
                            config_parts.append(f"interface Eth-Trunk {lag_id}")
                            # 处理聚合物理口配置
                            for interface in lag.get('interfaces', []):
                                if interface:
                                    config_parts.append(f"interface {interface}")
                                    if lag_mode == 'lacp':
                                        config_parts.append(f"eth-trunk {lag_id} mode lacp")
                                    else:
                                        config_parts.append(f"eth-trunk {lag_id}")
                                    config_parts.append(f"quit")
                    config_parts.append("")
                
                # 12. DHCP服务配置由VLAN模板统一生成，此处不再重复生成
                # 跳过手动DHCP配置生成，避免与VLAN模板中的DHCP配置重复
                
                # 13. 生成防止环路RSTP配置
                if all_params.get('rstp_config'):
                    config_parts.append(f"# 防止环路RSTP配置")
                    config_parts.append(f"stp enable")
                    config_parts.append(f"stp mode rstp")
                    config_parts.append("")
                
                # 14. 生成增加文字描述配置
                if all_params.get('text_description_config'):
                    text_desc_config = all_params['text_description_config']
                    if text_desc_config:
                        # 端口描述
                        port_descs = text_desc_config.get('port_descriptions', [])
                        if port_descs:
                            config_parts.append(f"# 端口描述")
                            for desc in port_descs:
                                port = desc.get('port')
                                desc_text = desc.get('description')
                                if port and desc_text:
                                    config_parts.append(f"interface {port}")
                                    config_parts.append(f"description {desc_text}")
                                    config_parts.append(f"quit")
                            config_parts.append("")
                        
                        # VLAN描述
                        vlan_descs = text_desc_config.get('vlan_descriptions', [])
                        if vlan_descs:
                            config_parts.append(f"# VLAN描述")
                            for desc in vlan_descs:
                                vlan = desc.get('vlan')
                                desc_text = desc.get('description')
                                if vlan and desc_text:
                                    config_parts.append(f"vlan {vlan}")
                                    config_parts.append(f"description {desc_text}")
                                    config_parts.append(f"quit")
                            config_parts.append("")
                        
                        # VLAN虚拟接口IP描述
                        vlan_ip_descs = text_desc_config.get('vlan_ip_descriptions', [])
                        if vlan_ip_descs:
                            config_parts.append(f"# VLAN虚拟接口IP描述")
                            for desc in vlan_ip_descs:
                                vlan = desc.get('vlan')
                                desc_text = desc.get('description')
                                if vlan and desc_text:
                                    config_parts.append(f"interface Vlanif {vlan}")
                                    config_parts.append(f"description {desc_text}")
                                    config_parts.append(f"quit")
                            config_parts.append("")
                
                # 添加保存配置命令
                config_parts.append(f"# 保存配置")
                config_parts.append(f"save")
                config_parts.append("[y/N]: y")
                
                # 生成最终配置
                combined_config = "\n".join(config_parts)
                self.preview_text.setPlainText(combined_config)
                
                # 保存配置记录
                self.save_config_record(combined_config)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"生成配置失败: {str(e)}")
            return
        # 处理高级配置（合并链路聚合、静态路由、生成树和管理配置）
        elif config_type_display == "高级配置":
            try:
                # 为每种配置类型分别生成配置
                config_parts = []
                
                # 生成链路聚合配置（受开关控制）
                if hasattr(self, 'lag_enable_switch') and self.lag_enable_switch.isChecked():
                    linkagg_params = self.get_config_params("链路聚合")
                    if linkagg_params.get('lag_configs'):
                        linkagg_config = self.config_generator.generate_config(brand, self.device_type, "link_aggregation", linkagg_params)
                        config_parts.append(linkagg_config)
                else:
                    config_parts.append("# 链路聚合配置已禁用，未生成链路聚合相关配置")
                
                # 生成静态路由配置（受开关控制）
                if hasattr(self, 'route_enable_switch') and self.route_enable_switch.isChecked():
                    route_params = self.get_config_params("静态路由")
                    if route_params.get('route_configs'):
                        route_config = self.config_generator.generate_config(brand, self.device_type, "static_route", route_params)
                        config_parts.append(route_config)
                else:
                    config_parts.append("# 静态路由配置已禁用，未生成静态路由相关配置")
                
                # 生成生成树配置（受开关控制）
                if hasattr(self, 'stp_enable_switch') and self.stp_enable_switch.isChecked():
                    stp_params = self.get_config_params("生成树协议配置")
                    stp_config = self.config_generator.generate_config(brand, self.device_type, "stp", stp_params)
                    config_parts.append(stp_config)
                else:
                    config_parts.append("# 生成树配置已禁用，未生成生成树相关配置")
                
                # 生成管理配置（受开关控制）
                if hasattr(self, 'management_enable_switch') and self.management_enable_switch.isChecked():
                    management_params = self.get_config_params("管理配置")
                    management_config = self.config_generator.generate_config(brand, self.device_type, "management", management_params)
                    config_parts.append(management_config)
                else:
                    config_parts.append("# 管理配置已禁用，未生成管理相关配置")
                
                # 合并所有配置部分
                if config_parts:
                    combined_config = "\n\n".join(config_parts)
                    # 优化配置命令
                    lines = combined_config.split('\n')
                    optimized_lines = self.optimize_config_commands(lines)
                    optimized_config = "\n".join(optimized_lines)
                    self.preview_text.setPlainText(optimized_config)
                    
                    # 保存配置记录
                    self.save_config_record(optimized_config)
                else:
                    self.preview_text.setPlainText("# 没有生成任何配置，请先添加配置项")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"生成配置失败: {str(e)}")
            return
        # 处理ACL配置
        elif config_type_display == "ACL配置":
            try:
                # 生成ACL配置
                acl_params = self.get_config_params("ACL配置")
                acl_config = self.config_generator.generate_config(brand, self.device_type, "acl", acl_params)
                # 优化配置命令
                lines = acl_config.split('\n')
                optimized_lines = self.optimize_config_commands(lines)
                optimized_config = "\n".join(optimized_lines)
                self.preview_text.setPlainText(optimized_config)
                
                # 保存配置记录
                self.save_config_record(optimized_config)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"生成ACL配置失败: {str(e)}")
            return

        
        # 获取实际的配置类型键 - 改为不区分大小写查找
        config_type_display_lower = config_type_display.lower()
        config_type = None
        
        for display_name, type_key in config_type_map.items():
            if display_name.lower() == config_type_display_lower:
                config_type = type_key
                break
        
        if config_type is None:
            config_type = config_type_display_lower
        
        # 根据配置类型获取参数
        params = self.get_config_params(config_type_display)
        
        try:
            config = self.config_generator.generate_config(brand, self.device_type, config_type, params)
            # 优化配置命令
            lines = config.split('\n')
            optimized_lines = self.optimize_config_commands(lines)
            optimized_config = "\n".join(optimized_lines)
            self.preview_text.setPlainText(optimized_config)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"生成配置失败: {str(e)}")
    


    def add_vlan_row(self):
        """添加VLAN行"""
        row_count = self.vlan_table.rowCount()
        self.vlan_table.insertRow(row_count)
        
        # 设置新行的编辑器
        vlan_id_spin = QSpinBox()
        vlan_id_spin.setRange(1, 4094)
        self.vlan_table.setCellWidget(row_count, 0, vlan_id_spin)
        
        vlan_name_edit = QLineEdit()
        self.vlan_table.setCellWidget(row_count, 1, vlan_name_edit)
        
        # 添加IP地址输入框
        vlan_ip_edit = QLineEdit()
        vlan_ip_edit.setPlaceholderText("192.168.1.1")
        self.vlan_table.setCellWidget(row_count, 2, vlan_ip_edit)
        
        # 添加子网掩码输入框
        vlan_mask_edit = QLineEdit()
        vlan_mask_edit.setPlaceholderText("255.255.255.0")
        self.vlan_table.setCellWidget(row_count, 3, vlan_mask_edit)
    
    def remove_vlan_row(self):
        """删除选中的VLAN行"""
        selected_rows = self.vlan_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.vlan_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.vlan_table.rowCount()
            if row_count > 1:
                self.vlan_table.removeRow(row_count - 1)
    
    def add_dhcp_service_row(self):
        """添加DHCP服务配置行"""
        if hasattr(self, 'dhcp_service_table'):
            row_count = self.dhcp_service_table.rowCount()
            self.dhcp_service_table.insertRow(row_count)
            
            # 地址池名 - 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row_count: self.select_vlans(r, self.dhcp_service_table, 0, False))
            self.dhcp_service_table.setCellWidget(row_count, 0, select_vlan_btn)
            
            # 网段
            network_edit = QLineEdit()
            network_edit.setPlaceholderText("例如: 192.168.10.0")
            self.dhcp_service_table.setCellWidget(row_count, 1, network_edit)
            
            # 掩码
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            self.dhcp_service_table.setCellWidget(row_count, 2, mask_edit)
            
            # 网关
            gateway_edit = QLineEdit()
            gateway_edit.setPlaceholderText("例如: 192.168.10.1")
            self.dhcp_service_table.setCellWidget(row_count, 3, gateway_edit)
            
            # DNS
            dns_edit = QLineEdit()
            dns_edit.setPlaceholderText("例如: 8.8.8.8, 114.114.114.114")
            self.dhcp_service_table.setCellWidget(row_count, 4, dns_edit)
            
            # 不分配
            exclude_edit = QLineEdit()
            exclude_edit.setPlaceholderText("例如: 192.168.10.2 192.168.10.100-150")
            self.dhcp_service_table.setCellWidget(row_count, 5, exclude_edit)
            
            # 租期
            lease_spin = QSpinBox()
            lease_spin.setRange(1, 365)
            lease_spin.setValue(7)
            self.dhcp_service_table.setCellWidget(row_count, 6, lease_spin)
            
            # 调用方式下拉菜单
            call_mode_combo = QComboBox()
            call_mode_combo.addItems(["全局调用", "接口调用"])
            call_mode_combo.setCurrentText("全局调用")
            self.dhcp_service_table.setCellWidget(row_count, 7, call_mode_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.dhcp_service_table, r))
            self.dhcp_service_table.setCellWidget(row_count, 8, delete_btn)
    
    def add_dhcp_row(self):
        """添加DHCP配置行"""
        row_count = self.dhcp_table.rowCount()
        self.dhcp_table.insertRow(row_count)
        
        # 设置新行的编辑器
        dhcp_pool_name_edit = QLineEdit()
        self.dhcp_table.setCellWidget(row_count, 0, dhcp_pool_name_edit)
        
        dhcp_network_edit = QLineEdit()
        dhcp_network_edit.setPlaceholderText("192.168.1.0")
        self.dhcp_table.setCellWidget(row_count, 1, dhcp_network_edit)
        
        dhcp_mask_edit = QLineEdit()
        dhcp_mask_edit.setPlaceholderText("255.255.255.0")
        self.dhcp_table.setCellWidget(row_count, 2, dhcp_mask_edit)
        
        dhcp_gateway_edit = QLineEdit()
        dhcp_gateway_edit.setPlaceholderText("192.168.1.1")
        self.dhcp_table.setCellWidget(row_count, 3, dhcp_gateway_edit)
        
        # 添加DNS服务器输入框
        dhcp_dns_edit = QLineEdit()
        dhcp_dns_edit.setPlaceholderText("8.8.8.8, 114.114.114.114")
        self.dhcp_table.setCellWidget(row_count, 4, dhcp_dns_edit)
        
        # 添加IP租期输入框
        dhcp_lease_spin = QSpinBox()
        dhcp_lease_spin.setRange(1, 365)
        dhcp_lease_spin.setValue(7)  # 默认租期7天
        self.dhcp_table.setCellWidget(row_count, 5, dhcp_lease_spin)
        
        # 更新所有静态IP预留行中的DHCP池下拉列表
        self.update_all_static_pool_combos()
    
    def remove_dhcp_row(self):
        """删除选中的DHCP配置行"""
        selected_rows = self.dhcp_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.dhcp_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.dhcp_table.rowCount()
            if row_count > 1:
                self.dhcp_table.removeRow(row_count - 1)
        
        # 更新所有静态IP预留行中的DHCP池下拉列表
        self.update_all_static_pool_combos()
    
    def add_static_ip_row(self):
        """添加静态IP预留配置行"""
        row_count = self.static_ip_table.rowCount()
        self.static_ip_table.insertRow(row_count)
        
        # 设置新行的编辑器
        static_pool_combo = QComboBox()
        static_pool_combo.setPlaceholderText("选择DHCP池")
        # 更新DHCP池列表
        self.update_static_pool_combo(static_pool_combo)
        self.static_ip_table.setCellWidget(row_count, 0, static_pool_combo)
        
        static_mac_edit = QLineEdit()
        static_mac_edit.setPlaceholderText("00:11:22:33:44:55")
        self.static_ip_table.setCellWidget(row_count, 1, static_mac_edit)
        
        # 单一IP输入框
        static_ip_edit = QLineEdit()
        static_ip_edit.setPlaceholderText("192.168.1.100")
        static_ip_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)  # 允许垂直和水平拉伸
        static_ip_edit.setFixedHeight(25)  # 设置固定高度，适应表格行高
        self.static_ip_table.setCellWidget(row_count, 2, static_ip_edit)
    
    def update_static_pool_combo(self, combo):
        """更新静态IP预留配置中的DHCP池下拉列表"""
        # 清空当前列表
        combo.clear()
        combo.setPlaceholderText("选择DHCP池")
        
        # 添加所有已创建的DHCP池
        for row in range(self.dhcp_table.rowCount()):
            pool_name_widget = self.dhcp_table.cellWidget(row, 0)
            if pool_name_widget:
                pool_name = pool_name_widget.text()
                if pool_name:
                    combo.addItem(pool_name)
    
    def update_all_static_pool_combos(self):
        """更新所有静态IP预留行中的DHCP池下拉列表"""
        for row in range(self.static_ip_table.rowCount()):
            combo_widget = self.static_ip_table.cellWidget(row, 0)
            if isinstance(combo_widget, QComboBox):
                self.update_static_pool_combo(combo_widget)
    
    def remove_static_ip_row(self):
        """删除选中的静态IP预留配置行"""
        selected_rows = self.static_ip_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.static_ip_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.static_ip_table.rowCount()
            if row_count > 1:
                self.static_ip_table.removeRow(row_count - 1)
    
    def add_acl_row(self):
        """添加ACL规则行"""
        row_count = self.acl_table.rowCount()
        self.acl_table.insertRow(row_count)
        
        # 设置新行的编辑器
        acl_number_spin = QSpinBox()
        acl_number_spin.setRange(1, 9999)
        self.acl_table.setCellWidget(row_count, 0, acl_number_spin)
        
        acl_action_combo = QComboBox()
        acl_action_combo.addItems(["permit", "deny"])
        self.acl_table.setCellWidget(row_count, 1, acl_action_combo)
        
        acl_src_ip_edit = QLineEdit()
        acl_src_ip_edit.setPlaceholderText("源IP地址")
        self.acl_table.setCellWidget(row_count, 2, acl_src_ip_edit)
        
        acl_dst_ip_edit = QLineEdit()
        acl_dst_ip_edit.setPlaceholderText("目标IP地址")
        self.acl_table.setCellWidget(row_count, 3, acl_dst_ip_edit)
    
    def remove_acl_row(self):
        """删除选中的ACL规则行"""
        selected_rows = self.acl_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.acl_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.acl_table.rowCount()
            if row_count > 1:
                self.acl_table.removeRow(row_count - 1)
    

        """添加ACL规则行，支持不同ACL类型的字段配置"""
        if not hasattr(self, 'acl_rule_table'):
            return
        
        row_count = self.acl_rule_table.rowCount()
        self.acl_rule_table.insertRow(row_count)
        
        # 设置新行的内容
        rule_id_item = QTableWidgetItem(f"{row_count+1}")
        rule_id_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.acl_rule_table.setItem(row_count, 0, rule_id_item)
        
        # 启用/禁用开关
        enable_check = QCheckBox()
        enable_check.setChecked(initial_data.get('enabled', True) if initial_data else True)
        self.acl_rule_table.setCellWidget(row_count, 1, enable_check)
        
        # 根据ACL类型添加不同的字段
        if acl_type_index == 0:  # 基础 ACL（源IP + 动作）
            # 源IP
            src_ip_edit = QLineEdit()
            src_ip_edit.setPlaceholderText("源IP地址")
            if initial_data and 'src_ip' in initial_data:
                src_ip_edit.setText(initial_data['src_ip'])
            self.acl_rule_table.setCellWidget(row_count, 2, src_ip_edit)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny", "redirect"])
            if initial_data and 'action' in initial_data:
                action_combo.setCurrentText(initial_data['action'])
            self.acl_rule_table.setCellWidget(row_count, 3, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("规则描述")
            if initial_data and 'description' in initial_data:
                desc_edit.setText(initial_data['description'])
            self.acl_rule_table.setCellWidget(row_count, 4, desc_edit)
            
        elif acl_type_index == 1:  # 高级 ACL（源/目的IP + 协议 + 端口 + 动作）
            # 源IP
            src_ip_edit = QLineEdit()
            src_ip_edit.setPlaceholderText("源IP地址")
            if initial_data and 'src_ip' in initial_data:
                src_ip_edit.setText(initial_data['src_ip'])
            self.acl_rule_table.setCellWidget(row_count, 2, src_ip_edit)
            
            # 目标IP
            dst_ip_edit = QLineEdit()
            dst_ip_edit.setPlaceholderText("目标IP地址")
            if initial_data and 'dst_ip' in initial_data:
                dst_ip_edit.setText(initial_data['dst_ip'])
            self.acl_rule_table.setCellWidget(row_count, 3, dst_ip_edit)
            
            # 协议
            protocol_combo = QComboBox()
            protocol_combo.addItems(["IP", "TCP", "UDP", "ICMP"])
            if initial_data and 'protocol' in initial_data:
                protocol_combo.setCurrentText(initial_data['protocol'])
            self.acl_rule_table.setCellWidget(row_count, 4, protocol_combo)
            
            # 源端口
            src_port_edit = QLineEdit()
            src_port_edit.setPlaceholderText("源端口")
            if initial_data and 'src_port' in initial_data:
                src_port_edit.setText(initial_data['src_port'])
            self.acl_rule_table.setCellWidget(row_count, 5, src_port_edit)
            
            # 目标端口
            dst_port_edit = QLineEdit()
            dst_port_edit.setPlaceholderText("目标端口")
            if initial_data and 'dst_port' in initial_data:
                dst_port_edit.setText(initial_data['dst_port'])
            self.acl_rule_table.setCellWidget(row_count, 6, dst_port_edit)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny", "redirect"])
            if initial_data and 'action' in initial_data:
                action_combo.setCurrentText(initial_data['action'])
            self.acl_rule_table.setCellWidget(row_count, 7, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("规则描述")
            if initial_data and 'description' in initial_data:
                desc_edit.setText(initial_data['description'])
            self.acl_rule_table.setCellWidget(row_count, 8, desc_edit)
            
        elif acl_type_index == 2:  # 二层 ACL（MAC + 以太网类型 + 动作）
            # 源MAC
            src_mac_edit = QLineEdit()
            src_mac_edit.setPlaceholderText("源MAC地址")
            if initial_data and 'src_mac' in initial_data:
                src_mac_edit.setText(initial_data['src_mac'])
            self.acl_rule_table.setCellWidget(row_count, 2, src_mac_edit)
            
            # 目标MAC
            dst_mac_edit = QLineEdit()
            dst_mac_edit.setPlaceholderText("目标MAC地址")
            if initial_data and 'dst_mac' in initial_data:
                dst_mac_edit.setText(initial_data['dst_mac'])
            self.acl_rule_table.setCellWidget(row_count, 3, dst_mac_edit)
            
            # 以太网类型
            eth_type_combo = QComboBox()
            eth_type_combo.addItems(["IP", "ARP"])
            if initial_data and 'eth_type' in initial_data:
                eth_type_combo.setCurrentText(initial_data['eth_type'])
            self.acl_rule_table.setCellWidget(row_count, 4, eth_type_combo)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny"])
            if initial_data and 'action' in initial_data:
                action_combo.setCurrentText(initial_data['action'])
            self.acl_rule_table.setCellWidget(row_count, 5, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("规则描述")
            if initial_data and 'description' in initial_data:
                desc_edit.setText(initial_data['description'])
            self.acl_rule_table.setCellWidget(row_count, 6, desc_edit)
            
        elif acl_type_index == 3:  # 用户自定义 ACL（协议 + 偏移量 + 字段值 + 动作）
            # 协议
            protocol_combo = QComboBox()
            protocol_combo.addItems(["IP", "TCP", "UDP", "ICMP"])
            if initial_data and 'protocol' in initial_data:
                protocol_combo.setCurrentText(initial_data['protocol'])
            self.acl_rule_table.setCellWidget(row_count, 2, protocol_combo)
            
            # 偏移量
            offset_edit = QLineEdit()
            offset_edit.setPlaceholderText("偏移量")
            if initial_data and 'offset' in initial_data:
                offset_edit.setText(initial_data['offset'])
            self.acl_rule_table.setCellWidget(row_count, 3, offset_edit)
            
            # 字段值
            field_value_edit = QLineEdit()
            field_value_edit.setPlaceholderText("字段值")
            if initial_data and 'field_value' in initial_data:
                field_value_edit.setText(initial_data['field_value'])
            self.acl_rule_table.setCellWidget(row_count, 4, field_value_edit)
            
            # 动作
            action_combo = QComboBox()
            action_combo.addItems(["permit", "deny"])
            if initial_data and 'action' in initial_data:
                action_combo.setCurrentText(initial_data['action'])
            self.acl_rule_table.setCellWidget(row_count, 5, action_combo)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("规则描述")
            if initial_data and 'description' in initial_data:
                desc_edit.setText(initial_data['description'])
            self.acl_rule_table.setCellWidget(row_count, 6, desc_edit)
            
        # 更新规则状态统计
        self.update_acl_stats()
        

        """行移动后更新规则编号"""
        # 重新生成所有规则编号
        for r in range(self.acl_rule_table.rowCount()):
            rule_id_item = QTableWidgetItem(f"{r+1}")
            rule_id_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.acl_rule_table.setItem(r, 0, rule_id_item)
    

        """删除选中的ACL规则"""
        selected_rows = set()
        for item in self.acl_rule_table.selectedItems():
            selected_rows.add(item.row())
        
        if not selected_rows:
            QMessageBox.warning(self, "警告", "请先选择要删除的规则")
            return
        
        # 按降序删除行，避免索引问题
        for row in sorted(selected_rows, reverse=True):
            self.acl_rule_table.removeRow(row)
        
        # 更新规则编号
        for row in range(self.acl_rule_table.rowCount()):
            rule_id_item = self.acl_rule_table.item(row, 0)
            if rule_id_item:
                rule_id_item.setText(f"{row+1}")
        
        # 更新规则状态统计
        self.update_acl_stats()
    

        """全部启用ACL规则"""
        for row in range(self.acl_rule_table.rowCount()):
            enable_check = self.acl_rule_table.cellWidget(row, 1)
            if isinstance(enable_check, QCheckBox):
                enable_check.setChecked(True)
        
        # 更新规则状态统计
        self.update_acl_stats()
    

        """全部禁用ACL规则"""
        for row in range(self.acl_rule_table.rowCount()):
            enable_check = self.acl_rule_table.cellWidget(row, 1)
            if isinstance(enable_check, QCheckBox):
                enable_check.setChecked(False)
        
        # 更新规则状态统计
        self.update_acl_stats()
    
    def add_lag_row(self):
        """添加链路聚合配置行"""
        row_count = self.lag_table.rowCount()
        self.lag_table.insertRow(row_count)
        
        # 设置新行的编辑器
        lag_id_spin = QSpinBox()
        lag_id_spin.setRange(1, 100)
        self.lag_table.setCellWidget(row_count, 0, lag_id_spin)
        
        # 添加聚合模式选择下拉框
        lag_mode_combo = QComboBox()
        lag_mode_combo.addItems(["lacp", "static"])
        self.lag_table.setCellWidget(row_count, 1, lag_mode_combo)
        
        lag_interfaces_edit = QLineEdit()
        lag_interfaces_edit.setPlaceholderText("例如: GigabitEthernet0/0/1, GigabitEthernet0/0/2")
        lag_interfaces_edit.setEnabled(False)
        self.lag_table.setCellWidget(row_count, 2, lag_interfaces_edit)
        
        # 添加选择接口按钮
        select_interface_btn = QPushButton("选择接口")
        select_interface_btn.clicked.connect(lambda: self.select_lag_interfaces(row_count))
        self.lag_table.setCellWidget(row_count, 3, select_interface_btn)
    
    def select_lag_interfaces(self, row_index):
        """选择链路聚合的成员接口"""
        # 检查是否已经生成了接口列表
        if not hasattr(self, 'interface_configs') or not self.interface_configs:
            QMessageBox.warning(self, "警告", "请先在VLAN配置中生成接口列表")
            return
        
        # 创建接口选择对话框
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QScrollArea, QCheckBox, QDialogButtonBox
        
        dialog = QDialog(self)
        dialog.setWindowTitle("选择成员接口")
        layout = QVBoxLayout(dialog)
        
        # 创建滚动区域
        scroll_area = QScrollArea(dialog)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        
        # 添加所有接口的复选框
        interface_checkboxes = []
        for config in self.interface_configs:
            interface = config['interface']
            checkbox = QCheckBox(interface)
            scroll_layout.addWidget(checkbox)
            interface_checkboxes.append(checkbox)
        
        scroll_area.setWidget(scroll_content)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)
        
        # 添加按钮
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 获取选择的接口
            selected_interfaces = []
            for checkbox in interface_checkboxes:
                if checkbox.isChecked():
                    selected_interfaces.append(checkbox.text())
            
            # 更新表格中的接口列表
            if selected_interfaces:
                interfaces_text = ", ".join(selected_interfaces)
                lag_interfaces_edit = self.lag_table.cellWidget(row_index, 1)
                lag_interfaces_edit.setText(interfaces_text)
    
    def remove_lag_row(self):
        """删除选中的链路聚合配置行"""
        selected_rows = self.lag_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.lag_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.lag_table.rowCount()
            if row_count > 1:
                self.lag_table.removeRow(row_count - 1)
    
    def add_route_row(self):
        """添加静态路由配置行（统一处理不同表格结构）"""
        if hasattr(self, 'route_table'):
            row_count = self.route_table.rowCount()
            self.route_table.insertRow(row_count)
            
            # 设置新行的编辑器
            route_dest_edit = QLineEdit()
            route_dest_edit.setPlaceholderText("目标网络")
            self.route_table.setCellWidget(row_count, 0, route_dest_edit)
            
            route_mask_edit = QLineEdit()
            route_mask_edit.setPlaceholderText("255.255.255.0")
            route_mask_edit.setText("255.255.255.0")
            self.route_table.setCellWidget(row_count, 1, route_mask_edit)
            
            route_next_hop_edit = QLineEdit()
            route_next_hop_edit.setPlaceholderText("下一跳地址")
            self.route_table.setCellWidget(row_count, 2, route_next_hop_edit)
            
            # 检查是否有优先级列（交换机开局表单的路由表格有5列）
            if self.route_table.columnCount() >= 5:
                # 添加优先级输入框
                priority_spin = QSpinBox()
                priority_spin.setRange(0, 255)
                priority_spin.setValue(60)
                self.route_table.setCellWidget(row_count, 3, priority_spin)
                
                # 添加删除按钮
                delete_btn = QPushButton("删除")
                delete_btn.setMaximumWidth(60)
                delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.route_table, r))
                self.route_table.setCellWidget(row_count, 4, delete_btn)
            elif self.route_table.columnCount() == 4:
                # 某些表格可能只有4列
                delete_btn = QPushButton("删除")
                delete_btn.setMaximumWidth(60)
                delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.route_table, r))
                self.route_table.setCellWidget(row_count, 3, delete_btn)
    
    def remove_route_row(self):
        """删除选中的静态路由配置行"""
        if hasattr(self, 'route_table'):
            selected_rows = self.route_table.selectionModel().selectedRows()
            if selected_rows:
                for row in reversed(selected_rows):
                    self.route_table.removeRow(row.row())
            else:
                # 如果没有选中行，删除最后一行
                row_count = self.route_table.rowCount()
                if row_count > 1:
                    self.route_table.removeRow(row_count - 1)
                
    def remove_acl_rule_row(self):
        """删除选中的ACL规则行"""
        if hasattr(self, 'acl_rule_table'):
            selected_rows = self.acl_rule_table.selectionModel().selectedRows()
            if selected_rows:
                for row in reversed(selected_rows):
                    self.acl_rule_table.removeRow(row.row())
            else:
                # 如果没有选中行，删除最后一行
                row_count = self.acl_rule_table.rowCount()
                if row_count > 1:
                    self.acl_rule_table.removeRow(row_count - 1)
    
    def remove_table_row(self, table, row):
        """删除表格指定行"""
        table.removeRow(row)
    
    def add_terminal_vlan_row(self):
        """添加VLAN常用配置-接终端行"""
        if hasattr(self, 'terminal_vlan_table'):
            row_count = self.terminal_vlan_table.rowCount()
            self.terminal_vlan_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.terminal_vlan_table))
            self.terminal_vlan_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_widget = QLabel("未选择")
            self.terminal_vlan_table.setCellWidget(row_count, 1, port_list_widget)
            
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row_count: self.select_vlans(r, self.terminal_vlan_table, 2, False))
            self.terminal_vlan_table.setCellWidget(row_count, 2, select_vlan_btn)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.terminal_vlan_table, r))
            self.terminal_vlan_table.setCellWidget(row_count, 3, delete_btn)
    
    def add_switch_vlan_row(self):
        """添加VLAN常用配置-接交换机行"""
        if hasattr(self, 'switch_vlan_table'):
            row_count = self.switch_vlan_table.rowCount()
            self.switch_vlan_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.switch_vlan_table))
            self.switch_vlan_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_widget = QLabel("未选择")
            self.switch_vlan_table.setCellWidget(row_count, 1, port_list_widget)
            
            # VLAN选项下拉菜单
            vlan_option_combo = QComboBox()
            vlan_option_combo.addItems(["允许所有vlan通过", "指定vlan通过"])
            # 将下拉菜单存储在字典中，以便后续访问
            if not hasattr(self, 'vlan_option_groups'):
                self.vlan_option_groups = {}
            self.vlan_option_groups[(self.switch_vlan_table, row_count)] = vlan_option_combo
            self.switch_vlan_table.setCellWidget(row_count, 2, vlan_option_combo)
            
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.setEnabled(False)  # 初始禁用
            select_vlan_btn.clicked.connect(lambda checked, r=row_count: self.select_vlans(r, self.switch_vlan_table, 3, True))
            self.switch_vlan_table.setCellWidget(row_count, 3, select_vlan_btn)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.switch_vlan_table, r))
            self.switch_vlan_table.setCellWidget(row_count, 4, delete_btn)
            
            # 连接下拉菜单信号，控制VLAN选择按钮的启用状态
            vlan_option_combo.currentIndexChanged.connect(lambda index, btn=select_vlan_btn: btn.setEnabled(index == 1))
    
    def add_vlan_ip_row(self):
        """添加VLAN IP配置行"""
        if hasattr(self, 'vlan_ip_table'):
            row_count = self.vlan_ip_table.rowCount()
            self.vlan_ip_table.insertRow(row_count)
            
            # 选择VLAN按钮
            select_vlan_btn = QPushButton("选择VLAN")
            select_vlan_btn.setMaximumWidth(100)
            select_vlan_btn.clicked.connect(lambda checked, r=row_count: self.select_vlans(r, self.vlan_ip_table, 0, False))
            self.vlan_ip_table.setCellWidget(row_count, 0, select_vlan_btn)
            
            # IP地址输入框
            ip_edit = QLineEdit()
            ip_edit.setPlaceholderText("例如: 192.168.10.1")
            self.vlan_ip_table.setCellWidget(row_count, 1, ip_edit)
            
            # 子网掩码输入框
            mask_edit = QLineEdit()
            mask_edit.setPlaceholderText("例如: 255.255.255.0")
            mask_edit.setText("255.255.255.0")
            self.vlan_ip_table.setCellWidget(row_count, 2, mask_edit)
            
            # 设置为子地址复选框
            sub_addr_check = QCheckBox()
            self.vlan_ip_table.setCellWidget(row_count, 3, sub_addr_check)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.vlan_ip_table, r))
            self.vlan_ip_table.setCellWidget(row_count, 4, delete_btn)
    

    
    def on_route_switch_toggled(self, checked):
        """处理路由配置开关状态变化"""
        if hasattr(self, 'route_table'):
            self.route_table.setEnabled(checked)
    
    def add_poe_row(self):
        """添加POE配置行"""
        if hasattr(self, 'poe_table'):
            row_count = self.poe_table.rowCount()
            self.poe_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.poe_table))
            self.poe_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.poe_table.setCellWidget(row_count, 1, port_list_label)
            
            # POE状态下拉菜单
            poe_status_combo = QComboBox()
            poe_status_combo.addItems(["开启POE", "关闭POE"])
            poe_status_combo.setCurrentIndex(0)  # 默认开启POE
            self.poe_table.setCellWidget(row_count, 2, poe_status_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.poe_table, r))
            self.poe_table.setCellWidget(row_count, 3, delete_btn)
    
    def add_port_status_row(self):
        """添加端口状态配置行"""
        if hasattr(self, 'port_status_table'):
            row_count = self.port_status_table.rowCount()
            self.port_status_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.port_status_table))
            self.port_status_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.port_status_table.setCellWidget(row_count, 1, port_list_label)
            
            # 端口状态下拉菜单
            port_status_combo = QComboBox()
            port_status_combo.addItems(["关闭这些端口", "开启这些端口"])
            port_status_combo.setCurrentIndex(0)  # 默认关闭端口
            self.port_status_table.setCellWidget(row_count, 2, port_status_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.port_status_table, r))
            self.port_status_table.setCellWidget(row_count, 3, delete_btn)
    
    def add_mgmt_port_row(self):
        """添加管理端口配置行"""
        if hasattr(self, 'mgmt_port_table'):
            row_count = self.mgmt_port_table.rowCount()
            self.mgmt_port_table.insertRow(row_count)
            
            # 端口输入框
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 24")
            self.mgmt_port_table.setCellWidget(row_count, 0, port_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.mgmt_port_table, r))
            self.mgmt_port_table.setCellWidget(row_count, 1, delete_btn)
    
    def add_trust_port_row(self):
        """添加信任端口配置行"""
        if hasattr(self, 'trust_port_table'):
            row_count = self.trust_port_table.rowCount()
            self.trust_port_table.insertRow(row_count)
            
            # 端口输入框
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 24")
            self.trust_port_table.setCellWidget(row_count, 0, port_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.trust_port_table, r))
            self.trust_port_table.setCellWidget(row_count, 1, delete_btn)
    
    def add_lag_interface_row(self):
        """添加聚合物理口配置行"""
        if hasattr(self, 'lag_interface_table'):
            row_count = self.lag_interface_table.rowCount()
            self.lag_interface_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.lag_interface_table))
            self.lag_interface_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.lag_interface_table.setCellWidget(row_count, 1, port_list_label)
            
            # 聚合口模式选择
            mode_combo = QComboBox()
            mode_combo.addItems(["lacp", "static"])
            self.lag_interface_table.setCellWidget(row_count, 2, mode_combo)
            
            # VLAN选项下拉菜单
            vlan_option_combo = QComboBox()
            vlan_option_combo.addItems(["允许所有vlan通过", "指定vlan通过"])
            vlan_option_combo.setCurrentIndex(0)  # 默认允许所有vlan通过
            self.lag_interface_table.setCellWidget(row_count, 3, vlan_option_combo)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.lag_interface_table, r))
            self.lag_interface_table.setCellWidget(row_count, 4, delete_btn)
    
    def add_edge_port_row(self):
        """添加边缘端口配置行"""
        if hasattr(self, 'edge_port_table'):
            row_count = self.edge_port_table.rowCount()
            self.edge_port_table.insertRow(row_count)
            
            # 选择端口按钮
            select_port_btn = QPushButton("选择端口")
            select_port_btn.setMaximumWidth(100)
            select_port_btn.clicked.connect(lambda checked, r=row_count: self.select_ports(r, self.edge_port_table))
            self.edge_port_table.setCellWidget(row_count, 0, select_port_btn)
            
            # 端口列表显示
            port_list_label = QLabel("未选择")
            self.edge_port_table.setCellWidget(row_count, 1, port_list_label)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.edge_port_table, r))
            self.edge_port_table.setCellWidget(row_count, 2, delete_btn)
    
    def add_port_desc_row(self):
        """添加端口描述行"""
        if hasattr(self, 'port_desc_table'):
            row_count = self.port_desc_table.rowCount()
            self.port_desc_table.insertRow(row_count)
            
            # 端口
            port_edit = QLineEdit()
            port_edit.setPlaceholderText("例如: 1")
            self.port_desc_table.setCellWidget(row_count, 0, port_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Server Port")
            self.port_desc_table.setCellWidget(row_count, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.port_desc_table, r))
            self.port_desc_table.setCellWidget(row_count, 2, delete_btn)
            
            # 更新表格视图
            self.port_desc_table.update()
            self.port_desc_table.repaint()
    
    def add_vlan_desc_row(self):
        """添加VLAN描述行"""
        if hasattr(self, 'vlan_desc_table'):
            row_count = self.vlan_desc_table.rowCount()
            self.vlan_desc_table.insertRow(row_count)
            
            # vlan号
            vlan_edit = QLineEdit()
            vlan_edit.setPlaceholderText("例如: 10")
            self.vlan_desc_table.setCellWidget(row_count, 0, vlan_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Server VLAN")
            self.vlan_desc_table.setCellWidget(row_count, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.vlan_desc_table, r))
            self.vlan_desc_table.setCellWidget(row_count, 2, delete_btn)
            
            # 更新表格视图
            self.vlan_desc_table.update()
            self.vlan_desc_table.repaint()
    
    def add_vlan_ip_desc_row(self):
        """添加VLAN虚拟接口IP描述行"""
        if hasattr(self, 'vlan_ip_desc_table'):
            row_count = self.vlan_ip_desc_table.rowCount()
            self.vlan_ip_desc_table.insertRow(row_count)
            
            # vlan号
            vlan_edit = QLineEdit()
            vlan_edit.setPlaceholderText("例如: 10")
            self.vlan_ip_desc_table.setCellWidget(row_count, 0, vlan_edit)
            
            # 描述
            desc_edit = QLineEdit()
            desc_edit.setPlaceholderText("例如: Management VLAN")
            self.vlan_ip_desc_table.setCellWidget(row_count, 1, desc_edit)
            
            # 删除按钮
            delete_btn = QPushButton("删除")
            delete_btn.setMaximumWidth(60)
            delete_btn.clicked.connect(lambda checked, r=row_count: self.remove_table_row(self.vlan_ip_desc_table, r))
            self.vlan_ip_desc_table.setCellWidget(row_count, 2, delete_btn)
            
            # 更新表格视图
            self.vlan_ip_desc_table.update()
            self.vlan_ip_desc_table.repaint()
    
    def select_ports(self, row, table):
        """选择端口的通用方法"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QScrollArea, QCheckBox, QDialogButtonBox, QLabel, QGridLayout
        
        # 检查是否已经生成了端口列表
        if not hasattr(self, 'interface_configs') or not self.interface_configs:
            QMessageBox.warning(self, "警告", "请先生成端口列表")
            return
        
        # 获取当前表格中所有已选择的端口
        selected_ports_in_table = set()
        for r in range(table.rowCount()):
            if r != row:  # 排除当前行
                port_list_widget = table.cellWidget(r, 1)
                if port_list_widget and isinstance(port_list_widget, QLabel):
                    port_abbrs = port_list_widget.text().split(", ")
                    for port_abbr in port_abbrs:
                        if port_abbr != "未选择":
                            # 将端口缩写转换为完整端口名
                            for config in self.interface_configs:
                                full_port_name = config['interface']
                                abbr = full_port_name.replace("FastEthernet", "E").replace("GigabitEthernet", "G").replace("TenGigabitEthernet", "Te")
                                if abbr == port_abbr:
                                    selected_ports_in_table.add(full_port_name)
                                    break
        
        # 创建选择端口对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("选择端口")
        dialog.setMinimumWidth(400)
        
        # 创建布局
        layout = QVBoxLayout(dialog)
        
        # 添加提示标签
        layout.addWidget(QLabel("请选择要配置的端口:"))
        
        # 创建滚动区域
        scroll_area = QScrollArea(dialog)
        scroll_content = QWidget()
        scroll_layout = QGridLayout(scroll_content)  # 使用网格布局，4列显示
        scroll_layout.setContentsMargins(5, 5, 5, 5)
        scroll_layout.setSpacing(5)
        
        # 添加所有端口的复选框，按4列排列
        port_checkboxes = []
        for index, config in enumerate(self.interface_configs):
            port_name = config['interface']
            # 提取端口缩写，如GigabitEthernet0/0/1 -> G0/0/1
            port_abbr = port_name.replace("FastEthernet", "E").replace("GigabitEthernet", "G").replace("TenGigabitEthernet", "Te")
            checkbox = QCheckBox(port_abbr)
            
            # 如果端口已被其他行选择，则禁用此复选框
            if port_name in selected_ports_in_table:
                checkbox.setEnabled(False)
            
            # 计算行列位置，4列排列
            row_pos = index // 4
            col_pos = index % 4
            scroll_layout.addWidget(checkbox, row_pos, col_pos)
            port_checkboxes.append((checkbox, port_name, port_abbr))
        
        scroll_area.setWidget(scroll_content)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)
        
        # 添加按钮
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 获取选择的端口
            selected_ports = []
            selected_port_abbrs = []
            for checkbox, port_name, port_abbr in port_checkboxes:
                if checkbox.isChecked():
                    selected_ports.append(port_name)
                    selected_port_abbrs.append(port_abbr)
            
            if selected_ports:
                # 更新表格中的端口列表
                port_list_label = QLabel(", ".join(selected_port_abbrs))
                table.setCellWidget(row, 1, port_list_label)
    
    def get_created_vlans(self):
        """获取所有已创建的VLAN列表"""
        vlans = []
        
        try:
            # 从vlan_table获取VLAN配置
            if hasattr(self, 'vlan_table'):
                for row in range(self.vlan_table.rowCount()):
                    vlan_id_widget = self.vlan_table.cellWidget(row, 0)
                    vlan_name_widget = self.vlan_table.cellWidget(row, 1)
                    
                    if vlan_id_widget and vlan_name_widget:
                        if hasattr(vlan_id_widget, 'value'):
                            try:
                                vlan_id = vlan_id_widget.value()
                                vlan_name = vlan_name_widget.text()
                                vlans.append((vlan_id, vlan_name))
                            except Exception as e:
                                print(f"获取单个VLAN配置失败: {e}")
            
            # 从single_vlan_edit获取VLAN配置
            if hasattr(self, 'single_vlan_edit'):
                try:
                    single_vlan_text = self.single_vlan_edit.text().strip()
                    if single_vlan_text:
                        import re
                        # 处理 "1 to 10" 格式
                        to_pattern = r'(\d+)\s+to\s+(\d+)'
                        to_matches = re.findall(to_pattern, single_vlan_text)
                        for match in to_matches:
                            try:
                                start = int(match[0])
                                end = int(match[1])
                                for vlan_id in range(start, end + 1):
                                    # 检查VLAN是否已存在于列表中
                                    if vlan_id not in [v[0] for v in vlans]:
                                        vlans.append((vlan_id, f'VLAN{vlan_id}'))
                            except Exception as e:
                                print(f"处理VLAN范围失败: {e}")
                        
                        # 处理 "1 2 3" 格式
                        space_pattern = r'(?<!to )(\d+)(?! to)'
                        space_matches = re.findall(space_pattern, single_vlan_text)
                        for match in space_matches:
                            try:
                                vlan_id = int(match)
                                # 检查VLAN是否已存在于列表中
                                if vlan_id not in [v[0] for v in vlans]:
                                    vlans.append((vlan_id, f'VLAN{vlan_id}'))
                            except Exception as e:
                                print(f"处理单个VLAN失败: {e}")
                except Exception as e:
                    print(f"处理single_vlan_edit失败: {e}")
            
            # 确保VLAN 1始终存在
            if 1 not in [v[0] for v in vlans]:
                vlans.append((1, 'VLAN1'))
            
            # 按VLAN ID排序
            vlans.sort(key=lambda x: x[0])
        except Exception as e:
            print(f"获取VLAN列表失败: {e}")
            # 返回默认VLAN列表，避免程序崩溃
            vlans = [(1, 'VLAN1'), (10, 'VLAN10'), (20, 'VLAN20')]
        
        return vlans
    


    def select_vlans(self, row, table, column, multiple=False):
        """选择VLAN的通用方法
        
        Args:
            row: 表格行索引
            table: 表格对象
            column: 要更新的表格列索引
            multiple: 是否允许多选（默认False）
        """
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QScrollArea, QCheckBox, QDialogButtonBox, QLabel, QRadioButton, QHBoxLayout, QGridLayout
        from PyQt6.QtCore import Qt
        
        # 获取已创建的VLAN列表
        created_vlans = self.get_created_vlans()
        
        if not created_vlans:
            # 确保在显示警告前有一个有效的父窗口
            try:
                if hasattr(self, 'parent') and self.parent():
                    QMessageBox.warning(self.parent(), "警告", "请先创建VLAN")
                else:
                    QMessageBox.warning(QWidget(), "警告", "请先创建VLAN")
            except Exception as e:
                print(f"警告框显示失败: {e}")
            return
        
        # 获取当前表格中所有已选择的VLAN
        selected_vlans_in_table = set()
        try:
            for r in range(table.rowCount()):
                if r != row:  # 排除当前行
                    # 确保列索引有效
                    if column < table.columnCount():
                        # 对于DHCP服务表格，VLAN信息显示在选择按钮本身
                        vlan_widget = table.cellWidget(r, column)
                        if vlan_widget:
                            if isinstance(vlan_widget, QPushButton):
                                # 如果是按钮，检查按钮文本是否已选择VLAN
                                try:
                                    btn_text = vlan_widget.text()
                                    if btn_text and btn_text != "选择VLAN":
                                        # 从按钮文本中提取VLAN ID
                                        import re
                                        vlan_id_match = re.search(r'VLAN(\d+)', btn_text)
                                        if vlan_id_match:
                                            vlan_id = int(vlan_id_match.group(1))
                                            selected_vlans_in_table.add(vlan_id)
                                except Exception as e:
                                    print(f"处理VLAN按钮失败: {e}")
                            elif isinstance(vlan_widget, QLabel):
                                # 如果是标签，直接获取文本
                                try:
                                    vlan_text = vlan_widget.text()
                                    if vlan_text and vlan_text != "未选择":
                                        # 从文本中提取VLAN ID
                                        import re
                                        vlan_id_match = re.search(r'VLAN(\d+)', vlan_text)
                                        if vlan_id_match:
                                            vlan_id = int(vlan_id_match.group(1))
                                            selected_vlans_in_table.add(vlan_id)
                                except Exception as e:
                                    print(f"处理VLAN标签失败: {e}")
                            elif hasattr(vlan_widget, 'text'):
                                # 如果是其他有text属性的控件
                                try:
                                    vlan_text = vlan_widget.text()
                                    if vlan_text and vlan_text != "未选择":
                                        # 从文本中提取VLAN ID
                                        import re
                                        vlan_id_match = re.search(r'VLAN(\d+)', vlan_text)
                                        if vlan_id_match:
                                            vlan_id = int(vlan_id_match.group(1))
                                            selected_vlans_in_table.add(vlan_id)
                                except Exception as e:
                                    print(f"处理其他VLAN控件失败: {e}")
        except Exception as e:
            print(f"遍历表格行失败: {e}")
        
        # 创建选择VLAN对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("选择VLAN")
        dialog.setMinimumWidth(400)
        
        # 创建布局
        layout = QVBoxLayout(dialog)
        
        # 添加提示标签
        layout.addWidget(QLabel("请选择要配置的VLAN:"))
        
        # 创建滚动区域
        scroll_area = QScrollArea(dialog)
        scroll_content = QWidget()
        scroll_layout = QGridLayout(scroll_content)  # 使用网格布局，4列显示
        scroll_layout.setContentsMargins(5, 5, 5, 5)
        scroll_layout.setSpacing(5)
        
        # 添加所有VLAN的复选框或单选按钮，按4列排列
        vlan_widgets = []
        for index, (vlan_id, vlan_name) in enumerate(created_vlans):
            if multiple:
                # 多选模式使用复选框
                widget = QCheckBox(f"VLAN{vlan_id}")
            else:
                # 单选模式使用单选按钮
                widget = QRadioButton(f"VLAN{vlan_id}")
            
            # 如果VLAN已被其他行选择，则禁用此控件
            if vlan_id in selected_vlans_in_table:
                widget.setEnabled(False)
            
            vlan_widgets.append((widget, vlan_id))
            
            # 计算行列位置，4列排列
            row_pos = index // 4
            col_pos = index % 4
            scroll_layout.addWidget(widget, row_pos, col_pos)
        
        scroll_area.setWidget(scroll_content)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)
        
        # 添加按钮
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                # 获取选择的VLAN
                selected_vlans = []
                for widget, vlan_id in vlan_widgets:
                    if widget.isChecked():
                        selected_vlans.append(vlan_id)
                
                if selected_vlans:
                    # 更新表格中的VLAN
                    if multiple:
                        # 多选模式显示所有选择的VLAN
                        vlan_text = ", ".join([f"VLAN{vlan}" for vlan in selected_vlans])
                    else:
                        # 单选模式只显示第一个选择的VLAN
                        vlan_text = f"VLAN{selected_vlans[0]}"
                    
                    # 检查当前表格是否为DHCP服务表格（通过表格标题判断）
                    is_dhcp_service_table = False
                    try:
                        if hasattr(table, 'horizontalHeader'):
                            header = table.horizontalHeader()
                            if header and header.sectionCount() > 0:
                                first_header = header.model().headerData(0, Qt.Orientation.Horizontal)
                                if first_header and "地址池名" in str(first_header):
                                    is_dhcp_service_table = True
                    except Exception as e:
                        print(f"获取表格标题失败: {e}")
                    
                    # 确保列索引有效
                    if column < table.columnCount():
                        if is_dhcp_service_table:
                            # 对于DHCP服务表格，保持按钮并更新按钮文本
                            try:
                                select_vlan_btn = QPushButton(vlan_text)
                                select_vlan_btn.setMaximumWidth(100)
                                select_vlan_btn.clicked.connect(lambda checked, r=row: self.select_vlans(r, table, column, multiple))
                                table.setCellWidget(row, column, select_vlan_btn)
                            except Exception as e:
                                print(f"更新DHCP服务表格VLAN按钮失败: {e}")
                        else:
                            # 其他表格显示为标签
                            try:
                                vlan_label = QLabel(vlan_text)
                                table.setCellWidget(row, column, vlan_label)
                            except Exception as e:
                                print(f"更新VLAN标签失败: {e}")
        except Exception as e:
            print(f"处理对话框结果失败: {e}")
    
    def update_add_row_methods(self):
        """更新添加行的方法，确保新行包含选择端口按钮"""
        # 该方法已不再需要，因为我们已经在类中直接定义了正确的添加行方法
        pass
    
    def add_mac_binding_row(self):
        """添加MAC绑定行"""
        row_count = self.mac_binding_table.rowCount()
        self.mac_binding_table.insertRow(row_count)
        
        # IP地址
        ip_edit = QLineEdit()
        ip_edit.setPlaceholderText("例如: 192.168.1.100")
        self.mac_binding_table.setCellWidget(row_count, 0, ip_edit)
        
        # MAC地址
        mac_edit = QLineEdit()
        mac_edit.setPlaceholderText("例如: 00e0-fc12-3456")
        self.mac_binding_table.setCellWidget(row_count, 1, mac_edit)
        
    def remove_mac_binding_row(self):
        """删除MAC绑定行"""
        selected_rows = self.mac_binding_table.selectionModel().selectedRows()
        if selected_rows:
            for row in reversed(selected_rows):
                self.mac_binding_table.removeRow(row.row())
        else:
            # 如果没有选中行，删除最后一行
            row_count = self.mac_binding_table.rowCount()
            if row_count > 1:
                self.mac_binding_table.removeRow(row_count - 1)
    
    def update_interface_vlans(self):
        """根据VLAN表格更新接口选择区域的VLAN下拉框"""
        # 收集所有VLAN ID
        vlan_ids = []
        
        # 检查是否存在vlan_table属性，如果不存在则使用默认VLAN列表
        if hasattr(self, 'vlan_table'):
            try:
                for row in range(self.vlan_table.rowCount()):
                    vlan_id_widget = self.vlan_table.cellWidget(row, 0)
                    if vlan_id_widget:
                        if hasattr(vlan_id_widget, 'value'):
                            vlan_id = vlan_id_widget.value()
                            if vlan_id not in vlan_ids:
                                vlan_ids.append(vlan_id)
            except Exception as e:
                # 如果访问vlan_table时出现异常，使用默认VLAN列表
                vlan_ids = list(range(1, 21))
        else:
            # 如果没有vlan_table属性，使用默认VLAN列表
            vlan_ids = list(range(1, 21))
        
        # 排序VLAN ID
        vlan_ids.sort()
        
        # 更新所有接口选择区域的VLAN下拉框
        if hasattr(self, 'interface_configs'):
            for config in self.interface_configs:
                try:
                    # 清空现有选项，保留默认的"-"选项
                    vlan_combo = config['vlan']
                    if isinstance(vlan_combo, QComboBox):
                        current_selection = vlan_combo.currentText()
                        vlan_combo.clear()
                        vlan_combo.addItem("-")
                        
                        # 添加VLAN表格中的VLAN ID
                        for vlan_id in vlan_ids:
                            vlan_combo.addItem(str(vlan_id))
                        
                        # 恢复之前的选择
                        valid_options = ["-"] + [str(id) for id in vlan_ids]
                        if current_selection in valid_options:
                            vlan_combo.setCurrentText(current_selection)
                except Exception as e:
                    # 忽略单个接口配置的异常，继续处理其他接口
                    pass
    
    def generate_interfaces(self):
        """根据配置的端口数量生成端口列表，采用固定5行12列排列"""
        # 清空现有表格内容
        if hasattr(self, 'port_table'):
            self.port_table.clearContents()
        
        # 接口配置存储 - 使用列表保持顺序
        self.interface_configs = []
        
        # 收集所有端口信息，按照百兆优先、千兆次之、万兆最后的顺序
        # 分别收集不同类型的端口
        fast_ports = []
        if self.fast_ethernet_count.value() > 0:
            for i in range(self.fast_ethernet_count.value()):
                fast_ports.append({
                    'full_name': f"FastEthernet0/{i+1}",
                    'abbr': f"E0/{i+1}",
                    'type': 'fast'
                })
        
        gig_ports = []
        if self.gigabit_ethernet_count.value() > 0:
            for i in range(self.gigabit_ethernet_count.value()):
                gig_ports.append({
                    'full_name': f"GigabitEthernet0/0/{i+1}",
                    'abbr': f"G0/0/{i+1}",
                    'type': 'gig'
                })
        
        ten_gig_ports = []
        if self.ten_gigabit_ethernet_count.value() > 0:
            for i in range(self.ten_gigabit_ethernet_count.value()):
                ten_gig_ports.append({
                    'full_name': f"TenGigabitEthernet0/0/{i+1}",
                    'abbr': f"Te0/0/{i+1}",
                    'type': 'ten_gig'
                })
        
        # 按照百兆优先、千兆次之、万兆最后的顺序合并端口
        all_ports = fast_ports + gig_ports + ten_gig_ports
        
        # 收集端口与VLAN的关联关系
        port_vlan_mapping = {}
        
        # 1. 处理VLAN常用配置-接终端
        if hasattr(self, 'terminal_vlan_table'):
            for row in range(self.terminal_vlan_table.rowCount()):
                # 获取端口列表
                port_list_widget = self.terminal_vlan_table.cellWidget(row, 1)
                # 获取VLAN信息
                vlan_widget = self.terminal_vlan_table.cellWidget(row, 2)
                
                if port_list_widget and vlan_widget:
                    port_list = port_list_widget.text()
                    if isinstance(vlan_widget, QLabel) and vlan_widget.text() and vlan_widget.text() != "选择VLAN":
                        vlan = vlan_widget.text()
                        # 解析端口列表，如 "G0/0/1, G0/0/2" -> ["G0/0/1", "G0/0/2"]
                        if port_list and port_list != "未选择":
                            ports = [port.strip() for port in port_list.split(",")]
                            for port in ports:
                                port_vlan_mapping[port] = vlan
        
        # 2. 处理VLAN常用配置-接交换机
        if hasattr(self, 'switch_vlan_table'):
            for row in range(self.switch_vlan_table.rowCount()):
                # 获取端口列表
                port_list_widget = self.switch_vlan_table.cellWidget(row, 1)
                # 获取VLAN信息
                vlan_widget = self.switch_vlan_table.cellWidget(row, 3)
                
                if port_list_widget and vlan_widget:
                    port_list = port_list_widget.text()
                    if isinstance(vlan_widget, QLabel) and vlan_widget.text() and vlan_widget.text() != "选择VLAN":
                        vlan = vlan_widget.text()
                        # 解析端口列表，如 "G0/0/1, G0/0/2" -> ["G0/0/1", "G0/0/2"]
                        if port_list and port_list != "未选择":
                            ports = [port.strip() for port in port_list.split(",")]
                            for port in ports:
                                port_vlan_mapping[port] = vlan
        
        # 最多显示5行，每行12个端口
        max_rows = 5
        ports_per_row = 12
        
        # 创建一个5行12列的二维列表来存储端口
        port_grid = [[None for _ in range(ports_per_row)] for _ in range(max_rows)]
        
        # 遍历所有端口，先按端口类型排序，再按端口号排序后填入网格
        # 端口类型优先级：百兆（fast）> 千兆（gig）> 万兆（ten_gig）
        all_ports_sorted = sorted(all_ports, key=lambda p: ( 
            0 if p['type'] == 'fast' else 1 if p['type'] == 'gig' else 2,  # 端口类型优先级
            int(p['full_name'].split('/')[-1])  # 端口号
        ))
        
        # 然后填入网格：按照百兆+千兆+万兆的顺序依次排列
        # 最多显示5行，每行12个端口，共60个端口
        for index, port in enumerate(all_ports_sorted):
            # 计算该端口应该放在第几行第几列
            if index < 60:  # 只处理前60个端口
                row = index // ports_per_row  # 0-based行索引
                col = index % ports_per_row   # 0-based列索引
                
                # 检查是否在显示范围内
                if row < max_rows:
                    port_grid[row][col] = port
        
        # 直接遍历二维网格，按行优先顺序填充表格
        for row in range(max_rows):
            for col in range(ports_per_row):
                port = port_grid[row][col]
                if port is not None:
                    # 检查端口是否已被配置
                    is_configured = False
                    vlan_number = None
                    
                    # 检查端口是否有VLAN配置
                    if port['abbr'] in port_vlan_mapping:
                        # 获取配置的VLAN，提取VLAN编号，如 "VLAN100" -> "100"
                        vlan = port_vlan_mapping[port['abbr']]
                        vlan_number = vlan.replace("VLAN", "")
                        is_configured = True
                    
                    # 为每个端口创建一个包含端口号和VLAN编号的垂直布局widget
                    port_widget = QWidget()
                    port_layout = QVBoxLayout(port_widget)  # 使用垂直布局
                    port_layout.setContentsMargins(2, 2, 2, 2)
                    port_layout.setSpacing(1)
                    
                    # 端口名称（缩写）
                    port_label = QLabel(port['abbr'])
                    port_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    if is_configured:
                        port_label.setStyleSheet("color: blue;")
                    port_layout.addWidget(port_label)
                    
                    # 如果端口已被配置，在端口号下方显示小字号的VLAN编号
                    if is_configured and vlan_number:
                        vlan_label = QLabel(f"VLAN{vlan_number}")
                        vlan_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        vlan_label.setStyleSheet("color: blue; font-size: 8px; font-weight: bold;")
                        port_layout.addWidget(vlan_label)
                    
                    port_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                    # 创建一个包含标签的自定义单元格widget
                    cell_widget = QWidget()
                    cell_layout = QVBoxLayout(cell_widget)
                    cell_layout.setContentsMargins(5, 5, 5, 5)
                    cell_layout.addWidget(port_widget)
                    cell_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                    # 设置单元格widget
                    if hasattr(self, 'port_table'):
                        self.port_table.setCellWidget(row, col, cell_widget)
                    
                    # 存储配置信息，包括VLAN
                    vlan_value = port_vlan_mapping.get(port['abbr'], None)
                    if vlan_value:
                        vlan_number = vlan_value.replace("VLAN", "")
                        vlan_value = int(vlan_number) if vlan_number.isdigit() else vlan_number
                    
                    self.interface_configs.append({
                        'interface': port['full_name'],
                        'mode': None,  # 不再使用端口模式
                        'vlan': vlan_value  # 存储VLAN配置
                    })
        
        # 更新添加行的方法，确保新行包含选择端口按钮
        self.update_add_row_methods()
        
        # 生成端口后，更新VLAN下拉框
        self.update_interface_vlans()
    
    def open_stp_config_dialog(self):
        """打开生成树协议配置对话框"""
        from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QCheckBox
        
        # 创建对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("生成树协议配置")
        dialog.setMinimumWidth(300)
        
        # 创建布局
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # 生成树模式选择
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(10)
        mode_label = QLabel("生成树模式:")
        mode_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        mode_layout.addWidget(mode_label)
        
        mode_combo = QComboBox()
        mode_combo.addItems(["RSTP", "STP"])
        mode_combo.setCurrentText(self.stp_mode)
        mode_layout.addWidget(mode_combo)
        layout.addLayout(mode_layout)
        
        # 生成树状态选择
        enable_layout = QHBoxLayout()
        enable_layout.setSpacing(10)
        enable_check = QCheckBox("启用生成树协议")
        enable_check.setChecked(self.stp_enabled)
        enable_layout.addWidget(enable_check)
        enable_layout.addStretch()
        layout.addLayout(enable_layout)
        
        # 按钮盒
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 保存配置
            self.stp_mode = mode_combo.currentText()
            self.stp_enabled = enable_check.isChecked()
    

    
    def get_config_params(self, config_type):
        params = {}
        
        if config_type == "VLAN配置" or config_type == "VLAN和DHCP配置":
            vlans = []
            # 从self.interface_configs获取端口配置，这是在generate_interfaces方法中填充的
            interface_configs = self.interface_configs if hasattr(self, 'interface_configs') else []
            vlan_interfaces = []
            dhcp_configs = []
            
            # 收集所有VLAN配置，包括IP地址
            vlan_ids = []
            continuous_vlans = []  # 初始化连续VLAN列表，避免NameError
            
            # 1. 处理基础信息配置
            basic_info = {}
            if hasattr(self, 'device_name_edit'):
                basic_info['device_name'] = self.device_name_edit.text()
            
            # 2. 处理VLAN常用配置-接终端
            terminal_vlan_configs = []
            if hasattr(self, 'terminal_vlan_table'):
                for row in range(self.terminal_vlan_table.rowCount()):
                    # 获取端口列表
                    port_list_widget = self.terminal_vlan_table.cellWidget(row, 1)
                    # 获取VLAN信息
                    vlan_widget = self.terminal_vlan_table.cellWidget(row, 2)
                    
                    if port_list_widget and vlan_widget:
                        # 检查vlan_widget的类型，可能是QPushButton或QLabel
                        if isinstance(vlan_widget, QLabel):
                            vlan_text = vlan_widget.text()
                            if vlan_text and vlan_text != "选择VLAN":
                                terminal_vlan_config = {
                                    'ports': port_list_widget.text(),
                                    'vlan': vlan_text
                                }
                                terminal_vlan_configs.append(terminal_vlan_config)
            
            # 3. 处理VLAN常用配置-接交换机
            switch_vlan_configs = []
            if hasattr(self, 'switch_vlan_table'):
                for row in range(self.switch_vlan_table.rowCount()):
                    # 获取端口列表
                    port_list_widget = self.switch_vlan_table.cellWidget(row, 1)
                    # 获取VLAN选项
                    vlan_option_widget = self.switch_vlan_table.cellWidget(row, 2)
                    # 获取指定VLAN
                    specific_vlan_widget = self.switch_vlan_table.cellWidget(row, 3)
                    
                    if port_list_widget and vlan_option_widget and specific_vlan_widget:
                        # 获取VLAN选项（允许所有或指定VLAN）
                        vlan_option = "all"  # 默认允许所有
                        if isinstance(vlan_option_widget, QComboBox):
                            # 如果是下拉菜单
                            if vlan_option_widget.currentText() == "指定vlan通过":
                                vlan_option = "specific"
                        else:
                            # 兼容旧的单选按钮形式
                            for radio in vlan_option_widget.findChildren(QRadioButton):
                                if radio.isChecked():
                                    if radio.text() == "指定vlan通过":
                                        vlan_option = "specific"
                                    break
                        
                        # 获取指定VLAN列表
                        specific_vlans = ""
                        if isinstance(specific_vlan_widget, QLabel):
                            specific_vlans = specific_vlan_widget.text()
                        
                        switch_vlan_config = {
                            'ports': port_list_widget.text(),
                            'vlan_option': vlan_option,
                            'specific_vlans': specific_vlans
                        }
                        switch_vlan_configs.append(switch_vlan_config)
            
            # 4. 处理VLAN IP地址配置
            vlan_ip_configs = []
            if hasattr(self, 'vlan_ip_table'):
                for row in range(self.vlan_ip_table.rowCount()):
                    # 获取VLAN号
                    vlan_widget = self.vlan_ip_table.cellWidget(row, 0)
                    # 获取IP地址
                    ip_widget = self.vlan_ip_table.cellWidget(row, 1)
                    # 获取子网掩码
                    mask_widget = self.vlan_ip_table.cellWidget(row, 2)
                    # 获取是否为子地址
                    sub_addr_widget = self.vlan_ip_table.cellWidget(row, 3)
                    
                    if vlan_widget and ip_widget and mask_widget:
                        # 检查vlan_widget的类型，可能是QPushButton或QLabel
                        vlan_id = ""
                        if isinstance(vlan_widget, QLabel):
                            vlan_id = vlan_widget.text()
                        
                        if vlan_id and vlan_id != "选择VLAN":
                            vlan_ip_config = {
                                'vlan_id': vlan_id,
                                'ip': ip_widget.text(),
                                'mask': mask_widget.text(),
                                'is_sub_address': sub_addr_widget.isChecked() if sub_addr_widget else False
                            }
                            vlan_ip_configs.append(vlan_ip_config)
            
            # 5. 处理路由配置
            route_configs = []
            if hasattr(self, 'route_table'):
                for row in range(self.route_table.rowCount()):
                    dest_widget = self.route_table.cellWidget(row, 0)
                    mask_widget = self.route_table.cellWidget(row, 1)
                    next_hop_widget = self.route_table.cellWidget(row, 2)
                    
                    if dest_widget and mask_widget and next_hop_widget:
                        route_config = {
                            'dest': dest_widget.text(),
                            'mask': mask_widget.text(),
                            'next_hop': next_hop_widget.text(),
                            'priority': 60  # 默认优先级
                        }
                        route_configs.append(route_config)
            
            # 6. 处理POE配置（检查是否启用）
            poe_configs = []
            if hasattr(self, 'poe_expander') and self.poe_expander.isChecked() and hasattr(self, 'poe_table'):
                for row in range(self.poe_table.rowCount()):
                    # 获取端口列表
                    port_list_widget = self.poe_table.cellWidget(row, 1)
                    # 获取POE状态
                    poe_status_widget = self.poe_table.cellWidget(row, 2)
                    
                    if port_list_widget and poe_status_widget:
                        # 获取POE状态
                        poe_status = "enable"  # 默认开启
                        if isinstance(poe_status_widget, QComboBox):
                            # 如果是下拉菜单
                            if poe_status_widget.currentText() == "关闭POE":
                                poe_status = "disable"
                        else:
                            # 兼容旧的单选按钮形式
                            for radio in poe_status_widget.findChildren(QRadioButton):
                                if radio.isChecked():
                                    if radio.text() == "关闭POE":
                                        poe_status = "disable"
                                    break
                        
                        poe_config = {
                            'ports': port_list_widget.text(),
                            'status': poe_status
                        }
                        poe_configs.append(poe_config)
            
            # 7. 处理开启/关闭端口配置（检查是否启用）
            port_status_configs = []
            if hasattr(self, 'port_status_expander') and self.port_status_expander.isChecked() and hasattr(self, 'port_status_table'):
                for row in range(self.port_status_table.rowCount()):
                    # 获取端口列表
                    port_list_widget = self.port_status_table.cellWidget(row, 1)
                    # 获取端口状态
                    status_widget = self.port_status_table.cellWidget(row, 2)
                    
                    if port_list_widget and status_widget:
                        # 获取端口状态
                        port_status = "shutdown"  # 默认关闭
                        if isinstance(status_widget, QComboBox):
                            # 如果是下拉菜单
                            if status_widget.currentText() == "开启这些端口":
                                port_status = "no shutdown"
                        else:
                            # 兼容旧的单选按钮形式
                            for radio in status_widget.findChildren(QRadioButton):
                                if radio.isChecked():
                                    if radio.text() == "开启这些端口":
                                        port_status = "no shutdown"
                                    break
                        
                        port_status_config = {
                            'ports': port_list_widget.text(),
                            'status': port_status
                        }
                        port_status_configs.append(port_status_config)
            
            # 8. 处理远程管理配置
            remote_mgmt_config = {}
            if hasattr(self, 'remote_mgmt_expander') and self.remote_mgmt_expander.isChecked():
                # 管理VLAN
                if hasattr(self, 'mgmt_vlan_edit'):
                    remote_mgmt_config['mgmt_vlan'] = self.mgmt_vlan_edit.text()
                # 管理IP
                if hasattr(self, 'mgmt_ip_edit'):
                    remote_mgmt_config['mgmt_ip'] = self.mgmt_ip_edit.text()
                # 管理掩码
                if hasattr(self, 'mgmt_mask_edit'):
                    remote_mgmt_config['mgmt_mask'] = self.mgmt_mask_edit.text()
                # 管理网关
                if hasattr(self, 'mgmt_gateway_edit'):
                    remote_mgmt_config['mgmt_gateway'] = self.mgmt_gateway_edit.text()
                # 管理用户名
                if hasattr(self, 'mgmt_username_edit'):
                    remote_mgmt_config['mgmt_username'] = self.mgmt_username_edit.text()
                # 管理密码
                if hasattr(self, 'mgmt_password_edit'):
                    remote_mgmt_config['mgmt_password'] = self.mgmt_password_edit.text()
                # 远程访问协议
                remote_mgmt_config['protocols'] = {
                    'telnet': self.telnet_check.isChecked() if hasattr(self, 'telnet_check') else False,
                    'ssh': self.ssh_check.isChecked() if hasattr(self, 'ssh_check') else True,
                    'web': self.web_check.isChecked() if hasattr(self, 'web_check') else False
                }
            
            # 9. 处理防止私接小路由器配置
            anti_router_config = {}
            if hasattr(self, 'anti_router_expander') and self.anti_router_expander.isChecked():
                # 开启的VLAN
                if hasattr(self, 'anti_router_vlan_edit'):
                    anti_router_config['enabled_vlans'] = self.anti_router_vlan_edit.text()
                # 信任端口
                trust_ports = []
                if hasattr(self, 'trust_port_table'):
                    for row in range(self.trust_port_table.rowCount()):
                        port_widget = self.trust_port_table.cellWidget(row, 0)
                        if port_widget:
                            port = port_widget.text()
                            if port:
                                trust_ports.append(port)
                anti_router_config['trust_ports'] = trust_ports
            
            # 10. 处理端口聚合配置
            lag_configs = []
            if hasattr(self, 'lag_expander') and self.lag_expander.isChecked():
                # 聚合组编号
                lag_id = ""
                if hasattr(self, 'lag_id_edit'):
                    lag_id = self.lag_id_edit.text()
                
                # 聚合物理口配置
                lag_interfaces = []
                if hasattr(self, 'lag_interface_table'):
                    for row in range(self.lag_interface_table.rowCount()):
                        # 获取端口列表
                        port_list_widget = self.lag_interface_table.cellWidget(row, 1)
                        # 获取聚合口模式
                        mode_widget = self.lag_interface_table.cellWidget(row, 2)
                        
                        if port_list_widget and mode_widget:
                            ports = port_list_widget.text()
                            if ports and ports != "未选择":
                                # 将端口列表字符串转换为端口列表
                                port_list = [port.strip() for port in ports.split(',')]
                                lag_interfaces.extend(port_list)
                
                if lag_id and lag_interfaces:
                    lag_config = {
                        'lag_id': lag_id,
                        'interfaces': lag_interfaces,
                        'mode': 'lacp'  # 默认使用lacp模式
                    }
                    lag_configs.append(lag_config)
            
            # 11. 处理DHCP服务配置
            dhcp_service_configs = []
            dhcp_configs = []  # 初始化DHCP配置列表，用于模板生成
            if hasattr(self, 'dhcp_service_expander') and self.dhcp_service_expander.isChecked():
                if hasattr(self, 'dhcp_service_table'):
                    for row in range(self.dhcp_service_table.rowCount()):
                        # 地址池名
                        pool_name_widget = self.dhcp_service_table.cellWidget(row, 0)
                        # 网段
                        network_widget = self.dhcp_service_table.cellWidget(row, 1)
                        # 掩码
                        mask_widget = self.dhcp_service_table.cellWidget(row, 2)
                        # 网关
                        gateway_widget = self.dhcp_service_table.cellWidget(row, 3)
                        # DNS
                        dns_widget = self.dhcp_service_table.cellWidget(row, 4)
                        # 不分配
                        exclude_widget = self.dhcp_service_table.cellWidget(row, 5)
                        # 租期
                        lease_widget = self.dhcp_service_table.cellWidget(row, 6)
                        # 调用方式
                        call_mode_widget = self.dhcp_service_table.cellWidget(row, 7)
                        
                        if pool_name_widget and network_widget and mask_widget and gateway_widget:
                            pool_name = pool_name_widget.text()
                            network = network_widget.text()
                            mask = mask_widget.text()
                            gateway = gateway_widget.text()
                            dns = dns_widget.text() if dns_widget else ""
                            exclude = exclude_widget.text() if exclude_widget else ""
                            lease = lease_widget.value() if lease_widget else 7
                            
                            # 获取调用方式
                            call_mode = "vlan"  # 默认vlan调用
                            if call_mode_widget:
                                for radio in call_mode_widget.findChildren(QRadioButton):
                                    if radio.isChecked():
                                        if radio.text() == "物理接口调用":
                                            call_mode = "interface"
                                        break
                            
                            # 添加到dhcp_service_configs用于原有逻辑
                            dhcp_service_config = {
                                'pool_name': pool_name,
                                'network': network,
                                'mask': mask,
                                'gateway': gateway,
                                'dns': dns,
                                'exclude': exclude,
                                'lease': lease,
                                'call_mode': call_mode
                            }
                            dhcp_service_configs.append(dhcp_service_config)
                            
                            # 同时添加到dhcp_configs用于模板生成
                            dhcp_config = {
                                'pool_name': pool_name,
                                'network': network,
                                'mask': mask,
                                'gateway': gateway,
                                'dns_servers': dns,
                                'lease_days': lease,
                                'exclude': exclude
                            }
                            dhcp_configs.append(dhcp_config)
            
            # 12. 处理防止环路RSTP配置
            rstp_config = {}
            if hasattr(self, 'rstp_expander') and self.rstp_expander.isChecked():
                # RSTP优先级
                if hasattr(self, 'rstp_priority_combo'):
                    rstp_config['priority'] = self.rstp_priority_combo.currentText()
                # 边缘端口配置
                edge_ports = []
                if hasattr(self, 'edge_port_table'):
                    for row in range(self.edge_port_table.rowCount()):
                        # 获取端口列表
                        port_list_widget = self.edge_port_table.cellWidget(row, 1)
                        if port_list_widget:
                            ports = port_list_widget.text()
                            if ports and ports != "未选择":
                                edge_ports.append(ports)
                rstp_config['edge_ports'] = edge_ports
            
            # 13. 处理增加文字描述模块
            text_description_config = {}
            if hasattr(self, 'description_expander') and self.description_expander.isChecked():
                # 端口描述
                port_descriptions = []
                if hasattr(self, 'port_desc_table'):
                    for row in range(self.port_desc_table.rowCount()):
                        port_widget = self.port_desc_table.cellWidget(row, 0)
                        desc_widget = self.port_desc_table.cellWidget(row, 1)
                        if port_widget and desc_widget:
                            port = port_widget.text()
                            desc = desc_widget.text()
                            if port and desc:
                                port_descriptions.append({
                                    'port': port,
                                    'description': desc
                                })
                text_description_config['port_descriptions'] = port_descriptions
                
                # VLAN描述
                vlan_descriptions = []
                if hasattr(self, 'vlan_desc_table'):
                    for row in range(self.vlan_desc_table.rowCount()):
                        vlan_widget = self.vlan_desc_table.cellWidget(row, 0)
                        desc_widget = self.vlan_desc_table.cellWidget(row, 1)
                        if vlan_widget and desc_widget:
                            vlan = vlan_widget.text()
                            desc = desc_widget.text()
                            if vlan and desc:
                                vlan_descriptions.append({
                                    'vlan': vlan,
                                    'description': desc
                                })
                text_description_config['vlan_descriptions'] = vlan_descriptions
                
                # VLAN虚拟接口IP描述
                vlan_ip_descriptions = []
                if hasattr(self, 'vlan_ip_desc_table'):
                    for row in range(self.vlan_ip_desc_table.rowCount()):
                        vlan_widget = self.vlan_ip_desc_table.cellWidget(row, 0)
                        desc_widget = self.vlan_ip_desc_table.cellWidget(row, 1)
                        if vlan_widget and desc_widget:
                            vlan = vlan_widget.text()
                            desc = desc_widget.text()
                            if vlan and desc:
                                vlan_ip_descriptions.append({
                                    'vlan': vlan,
                                    'description': desc
                                })
                text_description_config['vlan_ip_descriptions'] = vlan_ip_descriptions
            
            # 处理single_vlan_edit输入框中的VLAN配置
            if hasattr(self, 'single_vlan_edit'):
                single_vlan_text = self.single_vlan_edit.text().strip()
                if single_vlan_text:
                    # 解析输入格式，支持 "1 to 10" 或 "1 2 3" 格式
                    import re
                    
                    # 处理 "1 to 10" 格式
                    to_pattern = r'(\d+)\s+to\s+(\d+)'
                    to_matches = re.findall(to_pattern, single_vlan_text)
                    for match in to_matches:
                        start = int(match[0])
                        end = int(match[1])
                        # 记录连续VLAN范围，用于模板生成batch命令
                        continuous_vlans.append((start, end))
                        # 同时添加到单个VLAN列表，用于后续处理
                        for vlan_id in range(start, end + 1):
                            # 检查VLAN ID是否已存在
                            if vlan_id not in vlan_ids:
                                vlan_ids.append(vlan_id)
                                vlans.append({
                                    'vlan_id': vlan_id,
                                    'vlan_name': f'VLAN{vlan_id}'
                                })
                    
                    # 处理 "1 2 3" 格式
                    # 先移除to格式的部分，避免重复处理
                    processed_text = single_vlan_text
                    for match in to_matches:
                        processed_text = processed_text.replace(f'{match[0]} to {match[1]}', '')
                    
                    # 提取剩余的数字
                    standalone_vlans = re.findall(r'\d+', processed_text)
                    for vlan_str in standalone_vlans:
                        vlan_id = int(vlan_str)
                        if vlan_id not in vlan_ids:
                            vlan_ids.append(vlan_id)
                            vlans.append({
                                'vlan_id': vlan_id,
                                'vlan_name': f'VLAN{vlan_id}'
                            })
                    
                    # 移除连续VLAN范围中的VLAN ID，避免重复生成命令
                    for start, end in continuous_vlans:
                        for vlan_id in range(start, end + 1):
                            # 从vlans列表中移除连续VLAN，只保留单个VLAN
                            vlans = [vlan for vlan in vlans if vlan['vlan_id'] != vlan_id]
            
            params = {
                'basic_info': basic_info,
                'vlans': vlans,
                'continuous_vlans': continuous_vlans,
                'terminal_vlan_configs': terminal_vlan_configs,
                'switch_vlan_configs': switch_vlan_configs,
                'vlan_ip_configs': vlan_ip_configs,
                'route_configs': route_configs,
                'poe_configs': poe_configs,
                'port_status_configs': port_status_configs,
                'remote_mgmt_config': remote_mgmt_config,
                'anti_router_config': anti_router_config,
                'lag_configs': lag_configs,
                'dhcp_service_configs': dhcp_service_configs,
                'rstp_config': rstp_config,
                'text_description_config': text_description_config,
                'interface_configs': interface_configs,
                'vlan_interfaces': vlan_interfaces,
                'dhcp_configs': dhcp_configs
            }
        elif config_type == "ACL配置":
            acl_configs = []
            
            # 获取ACL基本信息
            acl_type = self.acl_type_combo.currentText() if hasattr(self, 'acl_type_combo') else "基础 ACL（2000-2999）"
            acl_type_index = self.acl_type_combo.currentIndex() if hasattr(self, 'acl_type_combo') else 0
            acl_id = self.acl_id_spin.value() if hasattr(self, 'acl_id_spin') else 2000
            acl_name = self.acl_name_edit.text() if hasattr(self, 'acl_name_edit') else ""
            global_enable = self.global_enable_switch.isChecked() if hasattr(self, 'global_enable_switch') else True
            
            # 获取所有ACL配置 - 使用正确的表名 self.acl_rule_table，并检查是否存在
            if hasattr(self, 'acl_rule_table'):
                for row in range(self.acl_rule_table.rowCount()):
                    # 获取规则编号
                    rule_id_item = self.acl_rule_table.item(row, 0)
                    rule_id = int(rule_id_item.text()) if rule_id_item else row + 1
                    
                    # 获取启用状态
                    enable_widget = self.acl_rule_table.cellWidget(row, 1)
                    is_enabled = enable_widget.isChecked() if enable_widget else True
                    
                    # 获取表格实际列数
                    actual_col_count = self.acl_rule_table.columnCount()
                    
                    # 根据ACL类型获取不同的字段
                    acl_config = {
                        'rule_id': rule_id,
                        'enabled': is_enabled
                    }
                    
                    if acl_type_index == 0:  # 基础 ACL
                        # 源IP - 列2
                        if actual_col_count > 2:
                            src_ip_widget = self.acl_rule_table.cellWidget(row, 2)
                            acl_config['src_ip'] = src_ip_widget.text() if src_ip_widget else ""
                        else:
                            acl_config['src_ip'] = ""
                        
                        # 动作 - 列3
                        if actual_col_count > 3:
                            action_widget = self.acl_rule_table.cellWidget(row, 3)
                            acl_config['action'] = action_widget.currentText() if action_widget else "permit"
                        else:
                            acl_config['action'] = "permit"
                        
                        # 描述 - 列4
                        if actual_col_count > 4:
                            desc_widget = self.acl_rule_table.cellWidget(row, 4)
                            acl_config['description'] = desc_widget.text() if desc_widget else ""
                        else:
                            acl_config['description'] = ""
                        
                        # 默认值
                        acl_config['dst_ip'] = ""
                        acl_config['protocol'] = "IP"
                        acl_config['src_port'] = ""
                        acl_config['dst_port'] = ""
                        
                    elif acl_type_index == 1:  # 高级 ACL
                        # 源IP - 列2
                        if actual_col_count > 2:
                            src_ip_widget = self.acl_rule_table.cellWidget(row, 2)
                            acl_config['src_ip'] = src_ip_widget.text() if src_ip_widget else ""
                        else:
                            acl_config['src_ip'] = ""
                        
                        # 目标IP - 列3
                        if actual_col_count > 3:
                            dst_ip_widget = self.acl_rule_table.cellWidget(row, 3)
                            acl_config['dst_ip'] = dst_ip_widget.text() if dst_ip_widget else ""
                        else:
                            acl_config['dst_ip'] = ""
                        
                        # 协议 - 列4
                        if actual_col_count > 4:
                            protocol_widget = self.acl_rule_table.cellWidget(row, 4)
                            acl_config['protocol'] = protocol_widget.currentText() if protocol_widget else "IP"
                        else:
                            acl_config['protocol'] = "IP"
                        
                        # 源端口 - 列5
                        if actual_col_count > 5:
                            src_port_widget = self.acl_rule_table.cellWidget(row, 5)
                            acl_config['src_port'] = src_port_widget.text() if src_port_widget else ""
                        else:
                            acl_config['src_port'] = ""
                        
                        # 目标端口 - 列6
                        if actual_col_count > 6:
                            dst_port_widget = self.acl_rule_table.cellWidget(row, 6)
                            acl_config['dst_port'] = dst_port_widget.text() if dst_port_widget else ""
                        else:
                            acl_config['dst_port'] = ""
                        
                        # 动作 - 列7
                        if actual_col_count > 7:
                            action_widget = self.acl_rule_table.cellWidget(row, 7)
                            acl_config['action'] = action_widget.currentText() if action_widget else "permit"
                        else:
                            acl_config['action'] = "permit"
                        
                        # 描述 - 列8
                        if actual_col_count > 8:
                            desc_widget = self.acl_rule_table.cellWidget(row, 8)
                            acl_config['description'] = desc_widget.text() if desc_widget else ""
                        else:
                            acl_config['description'] = ""
                        
                    elif acl_type_index == 2:  # 二层 ACL
                        # 源MAC - 列2
                        if actual_col_count > 2:
                            src_mac_widget = self.acl_rule_table.cellWidget(row, 2)
                            acl_config['src_mac'] = src_mac_widget.text() if src_mac_widget else ""
                        else:
                            acl_config['src_mac'] = ""
                        
                        # 目标MAC - 列3
                        if actual_col_count > 3:
                            dst_mac_widget = self.acl_rule_table.cellWidget(row, 3)
                            acl_config['dst_mac'] = dst_mac_widget.text() if dst_mac_widget else ""
                        else:
                            acl_config['dst_mac'] = ""
                        
                        # 以太网类型 - 列4
                        if actual_col_count > 4:
                            eth_type_widget = self.acl_rule_table.cellWidget(row, 4)
                            acl_config['eth_type'] = eth_type_widget.currentText() if eth_type_widget else "IP"
                        else:
                            acl_config['eth_type'] = "IP"
                        
                        # 动作 - 列5
                        if actual_col_count > 5:
                            action_widget = self.acl_rule_table.cellWidget(row, 5)
                            acl_config['action'] = action_widget.currentText() if action_widget else "permit"
                        else:
                            acl_config['action'] = "permit"
                        
                        # 描述 - 列6
                        if actual_col_count > 6:
                            desc_widget = self.acl_rule_table.cellWidget(row, 6)
                            acl_config['description'] = desc_widget.text() if desc_widget else ""
                        else:
                            acl_config['description'] = ""
                        
                        # 默认值
                        acl_config['src_ip'] = ""
                        acl_config['dst_ip'] = ""
                        acl_config['protocol'] = "IP"
                        acl_config['src_port'] = ""
                        acl_config['dst_port'] = ""
                        
                    elif acl_type_index == 3:  # 用户自定义 ACL
                        # 协议 - 列2
                        if actual_col_count > 2:
                            protocol_widget = self.acl_rule_table.cellWidget(row, 2)
                            acl_config['protocol'] = protocol_widget.currentText() if protocol_widget else "IP"
                        else:
                            acl_config['protocol'] = "IP"
                        
                        # 偏移量 - 列3
                        if actual_col_count > 3:
                            offset_widget = self.acl_rule_table.cellWidget(row, 3)
                            acl_config['offset'] = offset_widget.text() if offset_widget else ""
                        else:
                            acl_config['offset'] = ""
                        
                        # 字段值 - 列4
                        if actual_col_count > 4:
                            field_value_widget = self.acl_rule_table.cellWidget(row, 4)
                            acl_config['field_value'] = field_value_widget.text() if field_value_widget else ""
                        else:
                            acl_config['field_value'] = ""
                        
                        # 动作 - 列5
                        if actual_col_count > 5:
                            action_widget = self.acl_rule_table.cellWidget(row, 5)
                            acl_config['action'] = action_widget.currentText() if action_widget else "permit"
                        else:
                            acl_config['action'] = "permit"
                        
                        # 描述 - 列6
                        if actual_col_count > 6:
                            desc_widget = self.acl_rule_table.cellWidget(row, 6)
                            acl_config['description'] = desc_widget.text() if desc_widget else ""
                        else:
                            acl_config['description'] = ""
                        
                        # 默认值
                        acl_config['src_ip'] = ""
                        acl_config['dst_ip'] = ""
                        acl_config['src_port'] = ""
                        acl_config['dst_port'] = ""
                    
                    # 修改条件：允许源IP和目标IP都为空的规则（默认规则）
                    # 只需要规则启用，或者是默认规则（无具体IP配置）
                    if is_enabled:  # 只要规则启用就添加，包括默认规则
                        acl_configs.append(acl_config)
            
            # 添加ACL基本信息到参数中
            params = {
                'acl_type': acl_type,
                'acl_id': acl_id,
                'acl_name': acl_name,
                'global_enable': global_enable,
                'acl_configs': acl_configs,
                # 添加绑定目标信息
                'binding_target_type': getattr(self, 'binding_target_type', None),
                'binding_target_value': getattr(self, 'binding_target_value', None),
                'direction': self.direction_combo.currentText() if hasattr(self, 'direction_combo') else '入方向（inbound）'
            }
        elif config_type == "DHCP配置" or config_type == "路由和DHCP配置":
            dhcp_configs = []
            static_ip_reservations = []
            
            # 获取所有DHCP配置，检查dhcp_table是否存在
            if hasattr(self, 'dhcp_table'):
                for row in range(self.dhcp_table.rowCount()):
                    pool_name_widget = self.dhcp_table.cellWidget(row, 0)
                    network_widget = self.dhcp_table.cellWidget(row, 1)
                    mask_widget = self.dhcp_table.cellWidget(row, 2)
                    gateway_widget = self.dhcp_table.cellWidget(row, 3)
                    
                    # 获取DNS服务器
                    dns_widget = None
                    if self.dhcp_table.columnCount() > 4:
                        dns_widget = self.dhcp_table.cellWidget(row, 4)
                    
                    # 获取IP租期
                    lease_widget = None
                    if self.dhcp_table.columnCount() > 5:
                        lease_widget = self.dhcp_table.cellWidget(row, 5)
                    
                    if pool_name_widget and network_widget and mask_widget and gateway_widget:
                        pool_name = pool_name_widget.text()
                        network = network_widget.text()
                        mask = mask_widget.text()
                        gateway = gateway_widget.text()
                        
                        # 获取DNS服务器值
                        dns = dns_widget.text() if dns_widget else ""
                        
                        # 获取IP租期值
                        lease = lease_widget.value() if lease_widget else 7
                        
                        # 排除IP默认为空
                        exclude = ""
                        
                        if pool_name and network and mask and gateway:
                            dhcp_configs.append({
                                'pool_name': pool_name,
                                'network': network,
                                'mask': mask,
                                'gateway': gateway,
                                'dns': dns,
                                'lease': lease,
                                'exclude': exclude
                            })
            
            # 获取所有静态IP预留配置，检查static_ip_table是否存在
            if hasattr(self, 'static_ip_table'):
                for row in range(self.static_ip_table.rowCount()):
                    pool_combo_widget = self.static_ip_table.cellWidget(row, 0)
                    mac_widget = self.static_ip_table.cellWidget(row, 1)
                    ip_widget = self.static_ip_table.cellWidget(row, 2)
                    
                    if pool_combo_widget and mac_widget and ip_widget:
                        # 获取DHCP池名称
                        pool_name = pool_combo_widget.currentText()
                        mac = mac_widget.text()
                        ip = ip_widget.text()
                        
                        if pool_name and mac and ip:
                            static_ip_reservations.append({
                                'pool_name': pool_name,
                                'mac_address': mac,
                                'start_ip': ip,
                                'end_ip': ip
                            })
            
            # 如果是路由和DHCP配置，还需要获取路由配置
            if config_type == "路由和DHCP配置":
                route_configs = []
                # 获取所有静态路由配置，使用hasattr检查避免AttributeError
                if hasattr(self, 'route_table'):
                    for row in range(self.route_table.rowCount()):
                        dest_widget = self.route_table.cellWidget(row, 0)
                        mask_widget = self.route_table.cellWidget(row, 1)
                        next_hop_widget = self.route_table.cellWidget(row, 2)
                        
                        if dest_widget and mask_widget and next_hop_widget:
                            dest = dest_widget.text()
                            mask = mask_widget.text()
                            next_hop = next_hop_widget.text()
                            
                            if dest and mask and next_hop:
                                route_configs.append({
                                    'dest': dest,
                                    'mask': mask,
                                    'next_hop': next_hop
                                })
                
                # 获取OSPF配置
                ospf_config = {}
                if hasattr(self, 'ospf_process_id'):
                    ospf_config['process_id'] = self.ospf_process_id.value()
                    ospf_config['area'] = self.ospf_area.text()
                    ospf_config['network'] = self.ospf_network.text()
                    ospf_config['wildcard'] = self.ospf_wildcard.text()
                
                params = {
                    'dhcp_configs': dhcp_configs,
                    'static_ip_reservations': static_ip_reservations,
                    'route_configs': route_configs,
                    'ospf_config': ospf_config
                }
            else:
                params = {'dhcp_configs': dhcp_configs, 'static_ip_reservations': static_ip_reservations}
        elif config_type == "链路聚合":
            lag_configs = []
            
            # 获取所有链路聚合配置，使用hasattr检查避免AttributeError
            if hasattr(self, 'lag_table'):
                for row in range(self.lag_table.rowCount()):
                    id_widget = self.lag_table.cellWidget(row, 0)
                    mode_widget = self.lag_table.cellWidget(row, 1)  # 获取聚合模式部件
                    interfaces_widget = self.lag_table.cellWidget(row, 2)
                    
                    if id_widget and mode_widget and interfaces_widget:  # 检查模式部件是否存在
                        lag_id = id_widget.value()
                        lag_mode = mode_widget.currentText()  # 获取聚合模式
                        interfaces = interfaces_widget.text().split(',') if interfaces_widget.text() else []
                        
                        lag_configs.append({
                            'lag_id': lag_id,
                            'mode': lag_mode,  # 添加聚合模式
                            'interfaces': interfaces
                        })
            
            params = {'lag_configs': lag_configs}
        elif config_type == "静态路由":
            route_configs = []
            
            # 获取所有静态路由配置，使用hasattr检查避免AttributeError
            if hasattr(self, 'route_table'):
                for row in range(self.route_table.rowCount()):
                    dest_widget = self.route_table.cellWidget(row, 0)
                    mask_widget = self.route_table.cellWidget(row, 1)
                    next_hop_widget = self.route_table.cellWidget(row, 2)
                    
                    if dest_widget and mask_widget and next_hop_widget:
                        dest = dest_widget.text()
                        mask = mask_widget.text()
                        next_hop = next_hop_widget.text()
                        
                        if dest and mask and next_hop:
                            route_configs.append({
                                'dest': dest,
                                'mask': mask,
                                'next_hop': next_hop
                            })
            
            params = {'route_configs': route_configs}
        elif config_type == "OSPF动态路由":
            params = {
                'process_id': self.ospf_process_id.value() if hasattr(self, 'ospf_process_id') else 1,
                'area': self.ospf_area.text() if hasattr(self, 'ospf_area') else '0.0.0.0',
                'network': self.ospf_network.text() if hasattr(self, 'ospf_network') else '192.168.0.0',
                'wildcard': self.ospf_wildcard.text() if hasattr(self, 'ospf_wildcard') else '0.0.0.255'
            }
        elif config_type == "接口配置":
            params = {
                'interface_name': self.interface_name.text() if hasattr(self, 'interface_name') else 'GigabitEthernet0/0/1',
                'ip': self.interface_ip.text() if hasattr(self, 'interface_ip') else '',
                'mask': self.interface_mask.text() if hasattr(self, 'interface_mask') else ''
            }
        elif config_type == "NAT配置":
            params = {
                'nat_type': self.nat_type.currentText() if hasattr(self, 'nat_type') else '静态NAT',
                'internal_ip': self.nat_internal_ip.text() if hasattr(self, 'nat_internal_ip') else '',
                'external_ip': self.nat_external_ip.text() if hasattr(self, 'nat_external_ip') else ''
            }
        elif config_type == "安全策略":
            params = {
                'policy_name': self.policy_name.text() if hasattr(self, 'policy_name') else 'policy_1',
                'source_zone': self.policy_source_zone.text() if hasattr(self, 'policy_source_zone') else 'trust',
                'dest_zone': self.policy_dest_zone.text() if hasattr(self, 'policy_dest_zone') else 'untrust',
                'action': self.policy_action.currentText() if hasattr(self, 'policy_action') else 'permit'
            }
        elif config_type == "区域间策略":
            params = {
                'source_zone': self.zone_source.text() if hasattr(self, 'zone_source') else 'trust',
                'dest_zone': self.zone_dest.text() if hasattr(self, 'zone_dest') else 'untrust',
                'policy': self.zone_policy.currentText() if hasattr(self, 'zone_policy') else 'permit'
            }
        elif config_type == "路由配置":
            params = {
                'dest': self.fw_route_dest.text() if hasattr(self, 'fw_route_dest') else '',
                'mask': self.fw_route_mask.text() if hasattr(self, 'fw_route_mask') else '',
                'next_hop': self.fw_route_next_hop.text() if hasattr(self, 'fw_route_next_hop') else ''
            }
        elif config_type == "端口映射":
            params = {
                'internal_ip': self.map_internal_ip.text() if hasattr(self, 'map_internal_ip') else '',
                'internal_port': self.map_internal_port.value() if hasattr(self, 'map_internal_port') else 0,
                'external_port': self.map_external_port.value() if hasattr(self, 'map_external_port') else 0
            }
        elif config_type == "生成树协议配置":
            params = {
                'stp_enable': getattr(self, 'stp_enabled', True),
                'stp_mode': getattr(self, 'stp_mode', 'RSTP')
            }
        elif config_type == "管理配置":
            params = {
                'management_vlan_id': self.management_vlan_id.value() if hasattr(self, 'management_vlan_id') else 100,
                'management_ip': self.management_ip.text() if hasattr(self, 'management_ip') else '192.168.100.1',
                'management_mask': self.management_mask.text() if hasattr(self, 'management_mask') else '255.255.255.0',
                'telnet_enable': self.telnet_check.isChecked() if hasattr(self, 'telnet_check') else False,
                'ssh_enable': self.ssh_check.isChecked() if hasattr(self, 'ssh_check') else True,
                'web_enable': self.web_check.isChecked() if hasattr(self, 'web_check') else False,
                'username': self.username_edit.text() if hasattr(self, 'username_edit') else 'admin',
                'password': self.password_edit.text() if hasattr(self, 'password_edit') else 'admin123'
            }
        elif config_type == "基础设备命名与初始化":
            params = {
                'device_name': self.device_name_edit.text() if hasattr(self, 'device_name_edit') else 'Router-Core',
                'console_password': self.console_password_edit.text() if hasattr(self, 'console_password_edit') else 'Huawei@123'
            }
        elif config_type == "IPsec VPN":
            params = {
                'vpn_name': self.vpn_name_edit.text() if hasattr(self, 'vpn_name_edit') else 'vpn_to_branch',
                'local_ip': self.local_ip_edit.text() if hasattr(self, 'local_ip_edit') else '202.100.1.2',
                'remote_ip': self.remote_ip_edit.text() if hasattr(self, 'remote_ip_edit') else '202.100.2.2',
                'pre_shared_key': self.pre_shared_key_edit.text() if hasattr(self, 'pre_shared_key_edit') else 'Huawei@123',
                'local_subnet': self.local_subnet_edit.text() if hasattr(self, 'local_subnet_edit') else '192.168.0.0/24',
                'remote_subnet': self.remote_subnet_edit.text() if hasattr(self, 'remote_subnet_edit') else '172.16.0.0/24'
            }
        elif config_type == "VRRP冗余":
            params = {
                'vrrp_vrid': self.vrrp_vrid_spin.value() if hasattr(self, 'vrrp_vrid_spin') else 1,
                'vrrp_virtual_ip': self.vrrp_virtual_ip_edit.text() if hasattr(self, 'vrrp_virtual_ip_edit') else '192.168.10.1',
                'vrrp_priority': self.vrrp_priority_spin.value() if hasattr(self, 'vrrp_priority_spin') else 100
            }
        elif config_type == "多WAN负载均衡":
            params = {
                'lb_algorithm': self.lb_algorithm_combo.currentText() if hasattr(self, 'lb_algorithm_combo') else '按源IP分配'
            }
        elif config_type == "MAC绑定":
            mac_bindings = []
            if hasattr(self, 'mac_binding_table'):
                for row in range(self.mac_binding_table.rowCount()):
                    ip_widget = self.mac_binding_table.cellWidget(row, 0)
                    mac_widget = self.mac_binding_table.cellWidget(row, 1)
                    if ip_widget and mac_widget:
                        ip = ip_widget.text()
                        mac = mac_widget.text()
                        if ip and mac:
                            mac_bindings.append({'ip': ip, 'mac': mac})
            params = {'mac_bindings': mac_bindings}
        elif config_type == "安全登录":
            params = {
                'ssh_enabled': self.ssh_enable_check.isChecked() if hasattr(self, 'ssh_enable_check') else True,
                'telnet_enabled': not self.telnet_disable_check.isChecked() if hasattr(self, 'telnet_disable_check') else False
            }
        elif config_type == "QoS配置":
            params = {
                'interface_name': self.interface_lr_name.text() if hasattr(self, 'interface_lr_name') else 'GigabitEthernet0/0/1',
                'lr_cir': self.lr_cir_spin.value() if hasattr(self, 'lr_cir_spin') else 10240,
                'lr_cbs': self.lr_cbs_spin.value() if hasattr(self, 'lr_cbs_spin') else 153600
            }
        elif config_type == "IPv6配置":
            params = {
                'ipv6_interface_name': self.ipv6_interface_name.text() if hasattr(self, 'ipv6_interface_name') else 'GigabitEthernet0/0/1',
                'ipv6_address': self.ipv6_address_edit.text() if hasattr(self, 'ipv6_address_edit') else '2001:db8:1::1/64',
                'ipv6_dhcp_enabled': self.ipv6_dhcp_check.isChecked() if hasattr(self, 'ipv6_dhcp_check') else False
            }
        
        return params
    
    def export_config(self, file_type):
        config = self.preview_text.toPlainText()
        if not config:
            QMessageBox.warning(self, "警告", "没有可导出的配置")
            return
        
        options = QFileDialog.Options()
        file_filter = f"{file_type.upper()}文件 (*.{file_type});;所有文件 (*)"
        file_path, _ = QFileDialog.getSaveFileName(self, f"导出{file_type.upper()}配置", "", file_filter, options=options)
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(config)
                QMessageBox.information(self, "成功", f"配置已导出到: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出配置失败: {str(e)}")
    
    def save_config_record(self, config_content):
        """
        保存配置记录
        :param config_content: 配置内容
        """
        import datetime
        
        # 获取当前品牌和配置类型
        brand = self.brand_combo.currentText()
        config_type_display = self.config_tabs.tabText(self.config_tabs.currentIndex())
        
        # 创建配置记录字典
        config_record = {
            'timestamp': datetime.datetime.now(),
            'device_type': self.device_type,
            'brand': brand,
            'config_type': config_type_display,
            'config_content': config_content
        }
        
        # 将新记录添加到列表开头
        self.config_records.insert(0, config_record)
        
        # 如果记录数超过最大值，删除最旧的记录
        if len(self.config_records) > self.max_records:
            self.config_records.pop()
    
    def copy_command_to_clipboard(self):
        """一键复制命令到剪贴板"""
        config = self.preview_text.toPlainText()
        if not config:
            QMessageBox.warning(self, "警告", "没有可复制的配置")
            return
        
        # 获取剪贴板
        clipboard = QApplication.clipboard()
        # 将配置文本复制到剪贴板
        clipboard.setText(config)
        # 显示复制成功提示
        QMessageBox.information(self, "成功", "配置已复制到剪贴板！")
    
    def on_acl_type_changed(self):
        """
        ACL类型改变时的处理方法
        根据不同的ACL类型显示或隐藏不同的配置项
        """
        pass
    
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("网络设备配置与串口操作工具")
        
        # 获取主屏幕信息
        screen = self.screen()
        screen_geometry = screen.geometry()
        screen_width = screen_geometry.width()
        screen_height = screen_geometry.height()
        
        # 设置窗口为自适应大小，不固定尺寸
        self.resize(800, 600)  # 初始大小
        self.setMinimumSize(600, 400)  # 设置最小尺寸
        # 允许窗口根据内容自适应调整大小
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        # 创建主标签页
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        # 添加设备配置标签页
        self.switch_config = DeviceConfigWidget("switch")
        self.tabs.addTab(self.switch_config, "交换机开局")
        
        self.router_config = DeviceConfigWidget("router")
        self.tabs.addTab(self.router_config, "路由器/交换机配置")
        
        self.firewall_config = DeviceConfigWidget("firewall")
        self.tabs.addTab(self.firewall_config, "防火墙配置")
        
        # 添加串口终端标签页
        self.serial_terminal = SerialTerminal()
        self.tabs.addTab(self.serial_terminal, "串口终端")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.showMaximized()  # 窗口最大化显示
    sys.exit(app.exec())
