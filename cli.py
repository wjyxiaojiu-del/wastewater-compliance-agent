#!/usr/bin/env python3
"""排放智查 CLI — 法规数据校验与管理工具"""
import argparse
import json
import os
import sys

# Windows 终端 UTF-8 输出
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


def cmd_validate(args):
    """运行法规数据校验"""
    from validators.structure import validate_structure
    from validators.completeness import validate_completeness
    from validators.cross_check import validate_cross_check
    from validators.accuracy import validate_accuracy

    results = {
        "structure": validate_structure(),
        "completeness": validate_completeness(),
        "cross_check": validate_cross_check(),
        "accuracy": validate_accuracy(skip_fetch=not args.fetch),
    }

    has_errors = any(
        r.get("error_count", 0) > 0 for r in results.values()
    )

    if args.format == "json":
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        _print_validate_report(results)

    return 1 if has_errors else 0


def _print_validate_report(results):
    """终端彩色输出校验报告"""
    for section, data in results.items():
        label = {
            "structure": "结构一致性",
            "completeness": "完整性检查",
            "cross_check": "交叉比对",
            "accuracy": "数值准确性",
        }.get(section, section)

        error_count = data.get("error_count", 0)
        warning_count = data.get("warning_count", 0)

        if error_count > 0:
            status = f"\033[31m[X] {error_count} 错误\033[0m"
        elif warning_count > 0:
            status = f"\033[33m[!] {warning_count} 警告\033[0m"
        else:
            status = "\033[32m[OK] 通过\033[0m"

        print(f"\n{'='*50}")
        print(f"  {label}  {status}")
        print(f"{'='*50}")

        for issue in data.get("issues", []):
            level = issue.get("level", "INFO")
            prefix = {"ERROR": "\033[31m[X]\033[0m", "WARNING": "\033[33m[!]\033[0m", "INFO": "[i]"}.get(level, "[i]")
            print(f"  {prefix} {issue.get('message', '')}")

        if not data.get("issues"):
            print("  \033[32m[OK] 无问题\033[0m")


def cmd_fetch(args):
    """抓取/更新标准数据"""
    print("抓取功能待实现（Sprint 3）")
    return 0


def cmd_add_local(args):
    """地方标准管理"""
    from validators.local_standards import list_local_standards, load_local_standard, get_applicable_local_standard

    action = getattr(args, "local_action", "list")

    if action == "list":
        standards = list_local_standards()
        if args.format == "json":
            print(json.dumps(standards, ensure_ascii=False, indent=2))
        else:
            if not standards:
                print("暂无地方标准数据")
            else:
                print(f"已收录 {len(standards)} 个地方标准:\n")
                for s in standards:
                    province = s.get("province", "未知")
                    std_id = s.get("standard_id", "?")
                    name = s.get("standard_name", "?")
                    print(f"  [{province}] {std_id}: {name}")
        return 0

    elif action == "show":
        province = args.province
        standards = list_local_standards()
        province_standards = [s for s in standards if s.get("province") == province]
        if not province_standards:
            print(f"未找到 {province} 的地方标准")
            return 1
        if args.format == "json":
            print(json.dumps(province_standards, ensure_ascii=False, indent=2))
        else:
            for s in province_standards:
                print(f"\n{'='*50}")
                print(f"  {s.get('standard_name', '?')} ({s.get('standard_id', '?')})")
                print(f"  省份: {s.get('province', '?')}")
                print(f"  优先于国标: {s.get('priority_over_national', False)}")
                print(f"  发布日期: {s.get('issue_date', '?')}")
                print(f"  实施日期: {s.get('implement_date', '?')}")
                grades = s.get("grade_limits", {})
                print(f"  等级数: {len(grades)}")
                for grade_name, pollutants in grades.items():
                    if isinstance(pollutants, dict):
                        print(f"    {grade_name}: {len(pollutants)} 项指标")
        return 0

    elif action == "add":
        province = args.province
        standard_id = args.standard
        file_path = args.file
        if not file_path:
            print("请指定 --file 参数")
            return 1
        src = Path(file_path)
        if not src.exists():
            print(f"文件不存在: {file_path}")
            return 1
        # 复制到对应省份目录
        from backend.app.core.config import STANDARDS_DIR
        dest_dir = STANDARDS_DIR / "local" / province
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        import shutil
        shutil.copy2(src, dest)
        print(f"已添加地方标准: {province}/{src.name}")
        return 0

    return 0


def cmd_add_permit(args):
    """排污许可证管理"""
    from validators.permit_manager import list_permits, load_permit, find_permit_by_enterprise, get_permit_limits

    action = getattr(args, "permit_action", "list")

    if action == "list":
        permits = list_permits()
        if args.format == "json":
            print(json.dumps(permits, ensure_ascii=False, indent=2))
        else:
            if not permits:
                print("暂无排污许可证数据")
            else:
                print(f"已收录 {len(permits)} 个排污许可证:\n")
                for p in permits:
                    print(f"  {p.get('permit_id', '?')}: {p.get('enterprise_name', '?')} ({p.get('industry', '?')})")
        return 0

    elif action == "show":
        enterprise = args.enterprise
        permit = find_permit_by_enterprise(enterprise)
        if not permit:
            print(f"未找到企业的排污许可证: {enterprise}")
            return 1
        if args.format == "json":
            print(json.dumps(permit, ensure_ascii=False, indent=2))
        else:
            print(f"\n{'='*50}")
            print(f"  {permit.get('enterprise_name', '?')}")
            print(f"  许可证号: {permit.get('permit_id', '?')}")
            print(f"  行业: {permit.get('industry', '?')}")
            print(f"  地区: {permit.get('province', '?')} {permit.get('city', '')}")
            print(f"  有效期: {permit.get('issue_date', '?')} ~ {permit.get('expire_date', '?')}")
            ports = permit.get("discharge_ports", [])
            print(f"  排放口数: {len(ports)}")
            for port in ports:
                limits = port.get("limits", {})
                print(f"    {port.get('port_name', '?')}: {len(limits)} 项指标")
        return 0

    elif action == "add":
        enterprise = args.enterprise
        file_path = args.file
        src = Path(file_path)
        if not src.exists():
            print(f"文件不存在: {file_path}")
            return 1
        from backend.app.core.config import STANDARDS_DIR
        dest_dir = STANDARDS_DIR / "permits"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        import shutil
        shutil.copy2(src, dest)
        print(f"已添加排污许可证: {src.name}")
        return 0

    return 0


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器"""
    parser = argparse.ArgumentParser(
        prog="排放智查 CLI",
        description="工业废水排放标准合规诊断 — 法规数据校验与管理工具",
    )
    subparsers = parser.add_subparsers(dest="command", help="可用子命令")

    # validate
    p_validate = subparsers.add_parser("validate", help="运行法规数据校验")
    p_validate.add_argument(
        "--format", choices=["text", "json"], default="text",
        help="输出格式（默认 text）",
    )
    p_validate.add_argument(
        "--fetch", action="store_true", default=False,
        help="启用网络抓取进行数值准确性校验（默认跳过）",
    )
    p_validate.set_defaults(func=cmd_validate)

    # fetch
    p_fetch = subparsers.add_parser("fetch", help="抓取/更新标准数据")
    p_fetch.add_argument("--source", default="mee", help="数据来源（默认 mee=生态环境部）")
    p_fetch.set_defaults(func=cmd_fetch)

    # add-local
    p_local = subparsers.add_parser("add-local", help="地方标准管理")
    local_sub = p_local.add_subparsers(dest="local_action", help="操作")
    local_sub.required = False

    # add-local list
    p_local_list = local_sub.add_parser("list", help="列出所有地方标准")
    p_local_list.add_argument("--format", choices=["text", "json"], default="text")
    p_local_list.set_defaults(func=cmd_add_local, local_action="list")

    # add-local show
    p_local_show = local_sub.add_parser("show", help="查看省份的地方标准")
    p_local_show.add_argument("--province", required=True, help="省份名称")
    p_local_show.add_argument("--format", choices=["text", "json"], default="text")
    p_local_show.set_defaults(func=cmd_add_local, local_action="show")

    # add-local add
    p_local_add = local_sub.add_parser("add", help="添加地方标准")
    p_local_add.add_argument("--province", required=True, help="省份名称")
    p_local_add.add_argument("--standard", required=True, help="标准编号")
    p_local_add.add_argument("--file", required=True, help="标准 JSON 文件路径")
    p_local_add.set_defaults(func=cmd_add_local, local_action="add")

    p_local.set_defaults(func=cmd_add_local, local_action="list")

    # add-permit
    p_permit = subparsers.add_parser("add-permit", help="排污许可证管理")
    permit_sub = p_permit.add_subparsers(dest="permit_action", help="操作")
    permit_sub.required = False

    # add-permit list
    p_permit_list = permit_sub.add_parser("list", help="列出所有许可证")
    p_permit_list.add_argument("--format", choices=["text", "json"], default="text")
    p_permit_list.set_defaults(func=cmd_add_permit, permit_action="list")

    # add-permit show
    p_permit_show = permit_sub.add_parser("show", help="查看企业许可证")
    p_permit_show.add_argument("--enterprise", required=True, help="企业名称")
    p_permit_show.add_argument("--format", choices=["text", "json"], default="text")
    p_permit_show.set_defaults(func=cmd_add_permit, permit_action="show")

    # add-permit add
    p_permit_add = permit_sub.add_parser("add", help="添加许可证")
    p_permit_add.add_argument("--enterprise", required=True, help="企业名称")
    p_permit_add.add_argument("--file", required=True, help="许可证 JSON 文件路径")
    p_permit_add.set_defaults(func=cmd_add_permit, permit_action="add")

    p_permit.set_defaults(func=cmd_add_permit, permit_action="list")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
