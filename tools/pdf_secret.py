# -*- coding: utf-8 -*-
"""加密 PDF 样例的打开口令只从环境变量读取，仓库内不保存任何口令字面量。

评测方通过环境变量 PDF_DECRYPT_PASSWORD 分发加密附件的打开口令。本模块只负责
读取与校验：不提供默认值、不回显口令内容、不把口令写入任何文件。调用方在缺少该
环境变量时应显式失败，而不是退回到仓库内的常量。
"""
import os

PDF_PASSWORD_ENV = "PDF_DECRYPT_PASSWORD"


class MissingPasswordError(RuntimeError):
    """未设置 PDF_DECRYPT_PASSWORD 时抛出。"""


def is_set():
    """环境变量是否已设置且非空。"""
    return bool(os.environ.get(PDF_PASSWORD_ENV))


def missing_reason():
    """未设置时的可读原因（不含口令内容）。"""
    return "environment variable %s is not set" % PDF_PASSWORD_ENV


def password():
    """返回环境变量中的口令；未设置时抛 MissingPasswordError。"""
    value = os.environ.get(PDF_PASSWORD_ENV)
    if not value:
        raise MissingPasswordError(missing_reason())
    return value


def source_label():
    """口令来源标记，用于日志（只写来源，不写值）。"""
    return "env:%s" % PDF_PASSWORD_ENV
