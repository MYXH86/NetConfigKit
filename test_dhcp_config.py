#!/usr/bin/env python3
"""
测试DHCP配置命令生成功能
"""

import sys
import os
from PyQt6.QtWidgets import QApplication

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import DeviceConfigWidget

# 测试函数
def test_dhcp_config_generation():
    """测试DHCP配置命令生成"""
    print("开始测试DHCP配置命令生成...")
    
    # 创建测试对象
    # 首先创建交换机类型的对象，测试VLAN和DHCP配置
    switch_widget = DeviceConfigWidget("switch")
    switch_widget.brand_combo.setCurrentText("Huawei")
    
    # 然后创建路由器类型的对象，测试路由和DHCP配置以及DHCP配置
    router_widget = DeviceConfigWidget("router")
    router_widget.brand_combo.setCurrentText("Huawei")
    
    # 测试VLAN和DHCP配置
    print("\n=== 测试VLAN和DHCP配置 ===")
    
    # 测试VLAN和DHCP配置
    print("\n=== 测试VLAN和DHCP配置 ===")
    
    # 模拟DHCP服务配置
    if hasattr(switch_widget, 'dhcp_service_expander'):
        switch_widget.dhcp_service_expander.setChecked(True)
    
    # 设置DHCP服务表中的值（用于VLAN和DHCP配置）
    if hasattr(switch_widget, 'dhcp_service_table'):
        # 设置地址池名
        pool_name_widget = switch_widget.dhcp_service_table.cellWidget(0, 0)
        if pool_name_widget:
            pool_name_widget.setText("test_pool")
        
        # 设置网段
        network_widget = switch_widget.dhcp_service_table.cellWidget(0, 1)
        if network_widget:
            network_widget.setText("192.168.1.0")
        
        # 设置掩码
        mask_widget = switch_widget.dhcp_service_table.cellWidget(0, 2)
        if mask_widget:
            mask_widget.setText("255.255.255.0")
        
        # 设置网关
        gateway_widget = switch_widget.dhcp_service_table.cellWidget(0, 3)
        if gateway_widget:
            gateway_widget.setText("192.168.1.1")
        
        # 设置DNS服务器
        dns_widget = switch_widget.dhcp_service_table.cellWidget(0, 4)
        if dns_widget:
            dns_widget.setText("114.114.114.114 8.8.8.8")
        
        # 设置不分配IP
        exclude_widget = switch_widget.dhcp_service_table.cellWidget(0, 5)
        if exclude_widget:
            exclude_widget.setText("192.168.1.2 192.168.1.3")
        
        # 设置租期
        lease_widget = switch_widget.dhcp_service_table.cellWidget(0, 6)
        if lease_widget:
            lease_widget.setValue(30)
    
    # 调用get_config_params方法获取配置参数
    config_type = "VLAN和DHCP配置"
    params = switch_widget.get_config_params(config_type)
    
    # 检查是否包含dhcp_configs
    if 'dhcp_configs' in params:
        print(f"dhcp_configs: {params['dhcp_configs']}")
        if params['dhcp_configs']:
            print("✅ DHCP配置参数已正确收集")
        else:
            print("❌ dhcp_configs为空")
    else:
        print("❌ 配置参数中不包含dhcp_configs")
    
    # 测试路由和DHCP配置
    print("\n=== 测试路由和DHCP配置 ===")
    
    # 设置DHCP表中的值（用于路由和DHCP配置）
    if hasattr(router_widget, 'dhcp_table'):
        # 设置地址池名
        pool_name_widget = router_widget.dhcp_table.cellWidget(0, 0)
        if pool_name_widget:
            pool_name_widget.setText("test_pool")
        
        # 设置网段
        network_widget = router_widget.dhcp_table.cellWidget(0, 1)
        if network_widget:
            network_widget.setText("192.168.1.0")
        
        # 设置掩码
        mask_widget = router_widget.dhcp_table.cellWidget(0, 2)
        if mask_widget:
            mask_widget.setText("255.255.255.0")
        
        # 设置网关
        gateway_widget = router_widget.dhcp_table.cellWidget(0, 3)
        if gateway_widget:
            gateway_widget.setText("192.168.1.1")
    
    # 调用get_config_params方法获取配置参数
    config_type = "路由和DHCP配置"
    params = router_widget.get_config_params(config_type)
    
    # 检查是否包含dhcp_configs
    if 'dhcp_configs' in params:
        print(f"dhcp_configs: {params['dhcp_configs']}")
        if params['dhcp_configs']:
            print("✅ 路由和DHCP配置参数已正确收集")
        else:
            print("❌ 路由和DHCP配置中的dhcp_configs为空")
    else:
        print("❌ 路由和DHCP配置参数中不包含dhcp_configs")
    
    # 测试DHCP配置
    print("\n=== 测试DHCP配置 ===")
    
    # 设置DHCP表中的值（用于DHCP配置）
    if hasattr(router_widget, 'dhcp_table'):
        # 设置地址池名
        pool_name_widget = router_widget.dhcp_table.cellWidget(0, 0)
        if pool_name_widget:
            pool_name_widget.setText("test_pool")
        
        # 设置网段
        network_widget = router_widget.dhcp_table.cellWidget(0, 1)
        if network_widget:
            network_widget.setText("192.168.1.0")
        
        # 设置掩码
        mask_widget = router_widget.dhcp_table.cellWidget(0, 2)
        if mask_widget:
            mask_widget.setText("255.255.255.0")
        
        # 设置网关
        gateway_widget = router_widget.dhcp_table.cellWidget(0, 3)
        if gateway_widget:
            gateway_widget.setText("192.168.1.1")
    
    # 调用get_config_params方法获取配置参数
    config_type = "DHCP配置"
    params = router_widget.get_config_params(config_type)
    
    # 检查是否包含dhcp_configs
    if 'dhcp_configs' in params:
        print(f"dhcp_configs: {params['dhcp_configs']}")
        if params['dhcp_configs']:
            print("✅ DHCP配置参数已正确收集")
        else:
            print("❌ DHCP配置中的dhcp_configs为空")
    else:
        print("❌ DHCP配置参数中不包含dhcp_configs")
    
    print("\n测试完成!")

if __name__ == "__main__":
    # 创建QApplication对象
    app = QApplication(sys.argv)
    
    # 运行测试
    test_dhcp_config_generation()
    
    # 退出应用
    sys.exit(0)
