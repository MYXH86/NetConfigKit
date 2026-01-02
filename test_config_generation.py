#!/usr/bin/env python3
"""
测试脚本，用于检查配置生成功能是否正常工作
"""

import sys
import os

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import DeviceConfigWidget
from PyQt6.QtWidgets import QApplication

class TestConfigGeneration:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.widget = DeviceConfigWidget("switch")
    
    def test_get_config_params(self):
        """测试get_config_params方法是否正确收集所有13个功能模块的参数"""
        print("测试get_config_params方法...")
        
        # 调用get_config_params方法获取所有参数
        params = self.widget.get_config_params("VLAN和DHCP配置")
        
        # 检查是否包含所有13个功能模块的参数
        expected_keys = [
            'basic_info',                # 1. 基础信息配置
            'vlans',                     # 2. VLAN配置
            'continuous_vlans',          # 2. VLAN配置（连续VLAN）
            'terminal_vlan_configs',     # 3. VLAN常用配置-接终端
            'switch_vlan_configs',       # 4. VLAN常用配置-接交换机
            'vlan_ip_configs',           # 5. 配置VLAN IP地址
            'route_configs',             # 6. 路由配置
            'poe_configs',               # 7. POE配置
            'port_status_configs',       # 8. 开启/关闭端口配置
            'remote_mgmt_config',        # 9. 远程管理配置
            'anti_router_config',        # 10. 防止私接小路由器配置
            'lag_configs',               # 11. 端口聚合配置
            'dhcp_service_configs',      # 12. DHCP服务配置
            'rstp_config'                # 13. 防止环路RSTP配置
        ]
        
        print("\n期望的参数键:")
        for key in expected_keys:
            print(f"  - {key}")
        
        print("\n实际返回的参数键:")
        for key in params.keys():
            print(f"  - {key}")
        
        # 检查是否包含所有期望的键
        missing_keys = [key for key in expected_keys if key not in params]
        if missing_keys:
            print(f"\n❌ 缺少以下参数键: {missing_keys}")
            return False
        else:
            print("\n✅ 所有期望的参数键都存在")
            return True
    
    def test_generate_config(self):
        """测试generate_config方法是否正确生成配置命令"""
        print("\n测试generate_config方法...")
        
        # 设置一些测试数据
        self.widget.brand_combo.setCurrentText("Huawei")
        
        # 调用generate_config方法
        self.widget.generate_config()
        
        # 获取生成的配置
        config = self.widget.preview_text.toPlainText()
        
        # 使用变量存储换行符，避免f-string中的反斜杠问题
        newline = '\n'
        print(f"\n生成的配置命令长度: {len(config)} 字符")
        print(f"生成的配置命令行数: {len(config.split(newline))} 行")
        
        # 打印生成的配置内容
        print("\n生成的配置内容:")
        print("=" * 50)
        print(config)
        print("=" * 50)
        
        # 检查配置中是否包含关键命令
        expected_commands = [
            "system-view",
            # "sysname",  # 只有设置了设备名称才会生成，所以不检查
            "vlan",
            "interface",
            "port link-type",
            "save"
        ]
        
        print("\n检查关键命令是否存在:")
        all_commands_present = True
        for command in expected_commands:
            if command in config:
                print(f"  ✅ '{command}' 存在")
            else:
                print(f"  ❌ '{command}' 不存在")
                all_commands_present = False
        
        return all_commands_present
    
    def run_all_tests(self):
        """运行所有测试"""
        print("=" * 50)
        print("配置生成功能测试")
        print("=" * 50)
        
        test1_result = self.test_get_config_params()
        test2_result = self.test_generate_config()
        
        print("\n" + "=" * 50)
        print("测试结果总结")
        print("=" * 50)
        print(f"get_config_params测试: {'通过' if test1_result else '失败'}")
        print(f"generate_config测试: {'通过' if test2_result else '失败'}")
        
        if test1_result and test2_result:
            print("\n🎉 所有测试都通过了！")
            return True
        else:
            print("\n❌ 部分测试失败！")
            return False

if __name__ == "__main__":
    test = TestConfigGeneration()
    test.run_all_tests()
    sys.exit(0)