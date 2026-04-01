#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Tool Generator - 自動生成符合專案架構的 MCP Tool

此工具能夠根據輸入的配置檔案（JSON）自動產生 MCP tool，
生成的程式碼將符合本專案中其他 MCP tool 的標準架構。
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP


@dataclass
class ToolArg:
    """Tool function argument configuration."""
    name: str
    type: str
    description: str
    default: Optional[Any] = None


@dataclass
class ToolFunction:
    """Tool function configuration."""
    function_name: str
    description: str
    return_type: str
    args: List[ToolArg] = field(default_factory=list)
    return_description: str = ""
    implementation_hint: str = ""


@dataclass
class DataSource:
    """Data source configuration."""
    type: str = "none"
    path: str = ""


class TextDataParser:
    """純文字檔案解析器，支援多種標題格式"""
    
    # 支援的標題格式正則表達式（優先順序由高到低）
    PATTERNS = [
        # Markdown 標題 (## 標題) - 最可靠的格式
        (r'^#{1,3}\s+(.+)$', 'markdown'),
        # 方括號標題 (【標題】、[標題])
        (r'^[【\[](.+?)[】\]]\s*$', 'bracket'),
        # 冒號結尾標題（標題：） - 該行以冒號結尾且長度適中
        (r'^(.{2,30})[:：]\s*$', 'colon'),
    ]
    
    def __init__(self, content: str):
        """初始化解析器
        
        Args:
            content: 純文字內容
        """
        self.content = content
        self.sections = []
        self.title = ""
        self.summary = ""
        
    def parse(self) -> Dict[str, Any]:
        """解析文字內容，回傳結構化資料
        
        Returns:
            包含 title, summary, sections 的字典
        """
        lines = self.content.strip().split('\n')
        
        # 嘗試提取標題（第一行如果是標題格式）
        if lines:
            first_line = lines[0].strip()
            if first_line.startswith('#'):
                self.title = re.sub(r'^#+\s*', '', first_line)
                lines = lines[1:]
            elif not self._is_heading(first_line) and len(first_line) < 100:
                # 如果第一行不是標題且較短，可能是文件標題
                self.title = first_line
                lines = lines[1:]
        
        # 解析段落
        current_heading = ""
        current_content = []
        
        for line in lines:
            line = line.strip()
            if not line:
                if current_content:
                    current_content.append("")  # 保留空行
                continue
                
            heading = self._extract_heading(line)
            if heading:
                # 儲存前一個段落
                if current_heading or current_content:
                    self._add_section(current_heading, current_content)
                current_heading = heading
                current_content = []
            else:
                current_content.append(line)
        
        # 儲存最後一個段落
        if current_heading or current_content:
            self._add_section(current_heading, current_content)
        
        # 如果第一個段落沒有標題，將其作為摘要
        if self.sections and not self.sections[0].get('heading'):
            self.summary = self.sections[0].get('content', '')
            self.sections = self.sections[1:]
        
        return {
            "title": self.title,
            "summary": self.summary,
            "sections": self.sections
        }
    
    def _is_heading(self, line: str) -> bool:
        """判斷一行是否為標題"""
        return self._extract_heading(line) is not None
    
    def _extract_heading(self, line: str) -> Optional[str]:
        """從一行中提取標題，如果不是標題則回傳 None"""
        for pattern, pattern_type in self.PATTERNS:
            match = re.match(pattern, line)
            if match:
                return match.group(1)
        return None
    
    def _add_section(self, heading: str, content_lines: List[str]):
        """新增一個段落"""
        content = '\n'.join(content_lines).strip()
        if heading or content:
            self.sections.append({
                "heading": heading,
                "content": content
            })
    
    @classmethod
    def from_file(cls, file_path: str) -> 'TextDataParser':
        """從檔案載入並建立解析器
        
        Args:
            file_path: 檔案路徑
            
        Returns:
            TextDataParser 實例
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return cls(content)


@dataclass
class ToolConfig:
    """Complete tool configuration."""
    tool_name: str
    mcp_server_name: str
    description: str
    output_directory: str
    output_filename: str
    tools: List[ToolFunction]
    data_source: Optional[DataSource] = None


class ToolGenerator:
    """MCP Tool 程式碼生成器"""

    def __init__(self, project_root: Optional[Path] = None, agent_config_path: Optional[Path] = None):
        """初始化生成器

        Args:
            project_root: 專案根目錄路徑，預設為 generator_tools 的父目錄
            agent_config_path: Agent 設定檔路徑，預設自動檢測或使用環境變數 MCP_CONFIG_PATH
        """
        if project_root is None:
            self.project_root = Path(__file__).parent.parent
        else:
            self.project_root = project_root

        # Agent config 路徑設定
        if agent_config_path is None:
            # 優先使用環境變數
            env_config_path = os.environ.get('MCP_CONFIG_PATH')
            if env_config_path:
                self.agent_config_path = Path(env_config_path)
            else:
                # 自動檢測：假設 config.json 在 ../claude-mcp-project/config.json (相對於 library 目錄)
                auto_path = self.project_root.parent / "claude-mcp-project" / "config.json"
                self.agent_config_path = auto_path
        else:
            self.agent_config_path = agent_config_path

    def parse_config(self, config_path: str) -> ToolConfig:
        """解析配置檔案
        
        Args:
            config_path: 配置檔案路徑（相對於專案根目錄或絕對路徑）
            
        Returns:
            ToolConfig 物件
            
        Raises:
            FileNotFoundError: 配置檔案不存在
            ValueError: 配置格式錯誤
        """
        path = Path(config_path)
        if not path.is_absolute():
            path = self.project_root / path
            
        if not path.exists():
            raise FileNotFoundError(f"配置檔案不存在: {path}")
            
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        return self._parse_config_dict(data)

    def parse_config_from_string(self, config_json: str) -> ToolConfig:
        """從 JSON 字串解析配置
        
        Args:
            config_json: JSON 格式的配置字串
            
        Returns:
            ToolConfig 物件
        """
        data = json.loads(config_json)
        return self._parse_config_dict(data)

    def _parse_config_dict(self, data: Dict[str, Any]) -> ToolConfig:
        """從字典解析配置
        
        支援兩種格式：
        1. 完整格式：包含 tools, mcp_server_name, output_filename 等
        2. 簡化格式：使用 functions 代替 tools，自動生成缺少的欄位
        """
        tool_name = data["tool_name"]
        
        # 自動填入預設值
        mcp_server_name = data.get("mcp_server_name") or f"nchu_{tool_name}"
        output_directory = data.get("output_directory") or f"{tool_name}_tools"
        output_filename = data.get("output_filename") or f"{tool_name}_api.py"
        description = data.get("description", f"{tool_name} 查詢工具")
        
        # 解析資料來源（支援 data 或 data_source 鍵名）
        data_source = None
        ds_data = data.get("data_source") or data.get("data")
        if ds_data:
            if isinstance(ds_data, dict) and "type" in ds_data:
                # 標準格式: {"type": "json", "path": "..."}
                data_source = DataSource(
                    type=ds_data.get("type", "none"),
                    path=ds_data.get("path", "")
                )
            elif isinstance(ds_data, dict):
                # 內嵌資料格式：直接包含 title, summary, sections
                # 自動建立資料檔
                data_path = f"data/{tool_name}/{tool_name}_data.json"
                data_source = DataSource(type="json", path=data_path)
                # 儲存內嵌資料供後續使用
                data["_embedded_data"] = ds_data
            
        # 解析工具函數（支援 tools 或 functions 鍵名）
        tools = []
        tools_data = data.get("tools") or data.get("functions", [])
        
        for tool_data in tools_data:
            args = []
            # 支援 args 或 parameters 鍵名
            args_data = tool_data.get("args") or tool_data.get("parameters", [])
            
            for arg_data in args_data:
                args.append(ToolArg(
                    name=arg_data["name"],
                    type=arg_data.get("type", "str"),
                    description=arg_data.get("description", ""),
                    default=arg_data.get("default")
                ))
            
            # 支援 function_name 或 name 鍵名
            func_name = tool_data.get("function_name") or tool_data.get("name", "")
            
            tools.append(ToolFunction(
                function_name=func_name,
                description=tool_data.get("description", ""),
                return_type=tool_data.get("return_type") or tool_data.get("returns", "Dict"),
                args=args,
                return_description=tool_data.get("return_description", ""),
                implementation_hint=tool_data.get("implementation_hint", "")
            ))
            
        return ToolConfig(
            tool_name=tool_name,
            mcp_server_name=mcp_server_name,
            description=description,
            output_directory=output_directory,
            output_filename=output_filename,
            tools=tools,
            data_source=data_source
        )

    def create_config_from_text(
        self,
        text_file_path: str,
        tool_name: str,
        output_directory: Optional[str] = None,
        description: Optional[str] = None
    ) -> ToolConfig:
        """從純文字檔案自動生成配置
        
        Args:
            text_file_path: 純文字檔案路徑
            tool_name: 工具名稱 (snake_case)
            output_directory: 輸出目錄名稱，預設為 {tool_name}_tools
            description: 工具描述，預設從文字檔標題取得
            
        Returns:
            ToolConfig 物件
        """
        # 解析檔案路徑
        path = Path(text_file_path)
        if not path.is_absolute():
            path = self.project_root / path
            
        if not path.exists():
            raise FileNotFoundError(f"檔案不存在: {path}")
        
        # 解析純文字內容
        parser = TextDataParser.from_file(str(path))
        parsed_data = parser.parse()
        
        # 產生配置
        if not output_directory:
            output_directory = f"{tool_name}_tools"
        
        if not description:
            description = parsed_data.get("title", "") or f"{tool_name} 查詢工具"
        
        # 計算資料檔路徑（相對於專案根目錄）
        data_dir = f"data/{tool_name}"
        data_filename = f"{tool_name}_data.json"
        data_path = f"{data_dir}/{data_filename}"
        
        # 建立標準的 4 個 tool 函數
        prefix = tool_name
        tools = [
            ToolFunction(
                function_name=f"{prefix}_search",
                description="搜尋相關內容",
                return_type="Dict",
                args=[
                    ToolArg(name="keyword", type="str", description="搜尋關鍵字"),
                    ToolArg(name="limit", type="int", description="最多回傳幾筆結果", default=5)
                ],
                return_description="JSON格式的搜尋結果",
                implementation_hint="在DATA的sections中搜尋包含keyword的段落"
            ),
            ToolFunction(
                function_name=f"{prefix}_get_section",
                description="取得特定段落的完整內容",
                return_type="Dict",
                args=[
                    ToolArg(name="section_name", type="str", description="段落名稱")
                ],
                return_description="JSON格式的段落內容",
                implementation_hint="根據heading名稱找到對應的section並回傳"
            ),
            ToolFunction(
                function_name=f"{prefix}_list_sections",
                description="列出所有段落標題",
                return_type="Dict",
                args=[ToolArg(name="format", type="str", description="輸出格式，請輸入 'json'")],
                return_description="JSON格式的段落標題列表",
                implementation_hint="回傳所有sections的heading"
            ),
            ToolFunction(
                function_name=f"{prefix}_get_summary",
                description="取得摘要說明",
                return_type="Dict",
                args=[ToolArg(name="format", type="str", description="輸出格式，請輸入 'json'")],
                return_description="文件的標題和摘要",
                implementation_hint="回傳DATA的title和summary"
            )
        ]
        
        return ToolConfig(
            tool_name=tool_name,
            mcp_server_name=f"nchu_{tool_name}",
            description=description,
            output_directory=output_directory,
            output_filename=f"{tool_name}_api.py",
            tools=tools,
            data_source=DataSource(type="json", path=data_path)
        ), parsed_data, data_path

    def validate_config(self, config: ToolConfig) -> Dict[str, Any]:
        """驗證配置是否有效
        
        Args:
            config: ToolConfig 物件
            
        Returns:
            驗證結果字典，包含 valid 和 errors 欄位
        """
        errors = []
        
        # 驗證必要欄位
        if not config.tool_name:
            errors.append("tool_name 不可為空")
        if not config.mcp_server_name:
            errors.append("mcp_server_name 不可為空")
        if not config.output_directory:
            errors.append("output_directory 不可為空")
        if not config.output_filename:
            errors.append("output_filename 不可為空")
        if not config.output_filename.endswith('.py'):
            errors.append("output_filename 必須以 .py 結尾")
        if not config.tools:
            errors.append("至少需要定義一個 tool 函數")
            
        # 驗證函數名稱格式
        for tool in config.tools:
            if not re.match(r'^[a-z][a-z0-9_]*$', tool.function_name):
                errors.append(f"函數名稱 '{tool.function_name}' 格式不正確，應使用 snake_case")
                
        # 驗證資料來源
        if config.data_source and config.data_source.type == "json":
            if not config.data_source.path:
                errors.append("JSON 資料來源必須指定 path")
                
        return {
            "valid": len(errors) == 0,
            "errors": errors
        }

    def generate_code(self, config: ToolConfig) -> str:
        """生成 MCP Tool 程式碼
        
        Args:
            config: ToolConfig 物件
            
        Returns:
            生成的 Python 程式碼字串
        """
        lines = []
        
        # 檔案頭
        lines.append('#!/usr/bin/env python3')
        lines.append('# -*- coding: utf-8 -*-')
        lines.append(f'"""{config.description}"""')
        lines.append('')
        
        # Imports
        lines.append('import json')
        lines.append('from pathlib import Path')
        lines.append('from typing import Any, Dict, List, Optional')
        lines.append('')
        lines.append('from mcp.server.fastmcp import FastMCP')
        lines.append('')
        lines.append('')
        
        # 資料載入函數
        if config.data_source and config.data_source.type == "json":
            lines.append('def _load_data():')
            lines.append('    """Load data from JSON file."""')
            lines.append('    parent_dir = Path(__file__).parent.parent')
            lines.append(f'    json_path = parent_dir / "{config.data_source.path}"')
            lines.append("    with open(json_path, 'r', encoding='utf-8') as f:")
            lines.append('        return json.load(f)')
            lines.append('')
            lines.append('')
            lines.append('DATA = _load_data()')
        
        # FastMCP 初始化
        lines.append(f'mcp = FastMCP("{config.mcp_server_name}")')
        lines.append('')
        lines.append('')
        
        # 生成各個 tool 函數
        for tool in config.tools:
            lines.extend(self._generate_tool_function(tool, config))
            lines.append('')
            lines.append('')
        
        # 主程式入口
        lines.append('if __name__ == "__main__":')
        lines.append('    mcp.run(transport="stdio")')
        lines.append('')
        
        return '\n'.join(lines)

    def _generate_tool_function(self, tool: ToolFunction, config: ToolConfig) -> List[str]:
        """生成單個 tool 函數的程式碼
        
        根據函數名稱後綴自動生成對應的實作邏輯：
        - *_search: 搜尋 sections 和 summary 中包含關鍵字的內容
        - *_get_section: 根據 section 名稱回傳對應段落
        - *_list_sections: 列出所有 sections 的 heading
        - *_get_summary: 回傳 title 和 summary
        """
        lines = []
        
        # 裝飾器
        lines.append('@mcp.tool()')
        
        # 函數簽名
        args_str = self._generate_args_signature(tool.args)
        lines.append(f'def {tool.function_name}({args_str}) -> {tool.return_type}:')
        
        # Docstring
        lines.append(f'    """{tool.description}')
        
        if tool.args:
            lines.append('')
            lines.append('    Args:')
            for arg in tool.args:
                if arg.default is not None:
                    lines.append(f'        {arg.name}: {arg.description} (default: {repr(arg.default)})')
                else:
                    lines.append(f'        {arg.name}: {arg.description}')
        
        if tool.return_description:
            lines.append('')
            lines.append('    Returns:')
            lines.append(f'        {tool.return_description}')
        
        lines.append('    """')
        
        # 函數實作 - 根據函數名稱後綴生成對應邏輯
        lines.append('    try:')
        
        func_name = tool.function_name
        
        # 判斷函數類型並生成對應實作
        if func_name.endswith('_get_summary'):
            # get_summary: 回傳 title 和 summary
            lines.append('        return {')
            lines.append('            "title": DATA.get("title", ""),')
            lines.append('            "summary": DATA.get("summary", "")')
            lines.append('        }')
            
        elif func_name.endswith('_list_sections'):
            # list_sections: 列出所有 sections 的 heading
            lines.append('        sections = DATA.get("sections", [])')
            lines.append('        headings = [s.get("heading", "") for s in sections if s.get("heading")]')
            lines.append('        return {"sections": headings, "total": len(headings)}')
            
        elif func_name.endswith('_get_section'):
            # get_section: 根據 section 名稱回傳對應段落
            lines.append('        sections = DATA.get("sections", [])')
            lines.append('        for section in sections:')
            lines.append('            if section.get("heading", "").lower() == section_name.lower():')
            lines.append('                return {"found": True, "section": section}')
            lines.append('            # 也支援部分匹配')
            lines.append('            if section_name.lower() in section.get("heading", "").lower():')
            lines.append('                return {"found": True, "section": section}')
            lines.append('        return {"found": False, "section": None, "message": f"找不到段落: {section_name}"}')
            
        elif func_name.endswith('_search'):
            # search: 搜尋 sections 和 summary 中包含關鍵字的內容
            lines.append('        results = []')
            lines.append('        keyword_lower = keyword.lower()')
            lines.append('')
            lines.append('        # 搜尋 summary')
            lines.append('        summary = DATA.get("summary", "")')
            lines.append('        if keyword_lower in summary.lower():')
            lines.append('            results.append({')
            lines.append('                "type": "summary",')
            lines.append('                "content": summary,')
            lines.append('                "match": "summary"')
            lines.append('            })')
            lines.append('')
            lines.append('        # 搜尋 sections')
            lines.append('        for section in DATA.get("sections", []):')
            lines.append('            heading = section.get("heading", "")')
            lines.append('            content = section.get("content", "")')
            lines.append('            if keyword_lower in heading.lower() or keyword_lower in content.lower():')
            lines.append('                results.append({')
            lines.append('                    "type": "section",')
            lines.append('                    "heading": heading,')
            lines.append('                    "content": content,')
            lines.append('                    "match": "heading" if keyword_lower in heading.lower() else "content"')
            lines.append('                })')
            lines.append('')
            lines.append('        # 限制回傳數量')
            lines.append('        results = results[:limit]')
            lines.append('        return {"results": results, "total": len(results)}')
            
        else:
            # 預設：使用原本的範例程式碼
            if tool.implementation_hint:
                lines.append(f'        # {tool.implementation_hint}')
            else:
                lines.append('        # TODO: Implement logic here')
            lines.append('        results = []')
            lines.append('')
            if config.data_source and config.data_source.type == "json":
                lines.append('        # Search in loaded data')
                lines.append('        for key, value in DATA.items():')
                lines.append('            results.append({"key": key, "value": value})')
                lines.append('')
            # 回傳值
            if tool.return_type == 'str':
                lines.append('        return json.dumps({"results": results, "total": len(results)}, ensure_ascii=False, indent=2)')
            elif tool.return_type in ['Dict', 'Dict[str, Any]']:
                lines.append('        return {"results": results, "total": len(results)}')
            elif tool.return_type in ['List', 'List[Dict]', 'List[Dict[str, Any]]']:
                lines.append('        return results')
            else:
                lines.append('        return results')
            
        lines.append('')
        lines.append('    except Exception as e:')
        
        if tool.return_type == 'str':
            lines.append('        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)')
        else:
            lines.append('        return {"error": str(e), "results": [], "total": 0}')
        
        return lines

    def _generate_args_signature(self, args: List[ToolArg]) -> str:
        """生成函數參數簽名"""
        if not args:
            return ""
            
        parts = []
        for arg in args:
            if arg.default is not None:
                parts.append(f'{arg.name}: {arg.type} = {repr(arg.default)}')
            else:
                parts.append(f'{arg.name}: {arg.type}')
                
        return ', '.join(parts)

    def write_tool(self, config: ToolConfig, dry_run: bool = False, update_config: bool = True) -> Dict[str, Any]:
        """將生成的程式碼寫入檔案
        
        Args:
            config: ToolConfig 物件
            dry_run: 若為 True，只回傳程式碼而不寫入檔案
            update_config: 若為 True，自動更新 agent 設定檔 (default: True)
            
        Returns:
            結果字典，包含生成的程式碼和檔案路徑
        """
        code = self.generate_code(config)
        
        output_dir = self.project_root / config.output_directory
        output_path = output_dir / config.output_filename
        
        result = {
            "success": True,
            "code": code,
            "output_directory": str(output_dir),
            "output_path": str(output_path),
            "dry_run": dry_run
        }
        
        if not dry_run:
            # 創建目錄
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 寫入檔案
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(code)
            
            # 更新 Agent 設定檔
            if update_config:
                config_result = self.update_agent_config(config)
                result["agent_config"] = config_result
                if config_result.get("success"):
                    result["message"] = f"成功生成 MCP Tool: {output_path}，並已更新 Agent 設定"
                else:
                    result["message"] = f"成功生成 MCP Tool: {output_path}，但更新 Agent 設定失敗: {config_result.get('error', '')}"
            else:
                result["message"] = f"成功生成 MCP Tool: {output_path}"
        else:
            result["message"] = "Dry run 模式：程式碼未寫入檔案"
            
        return result

    def update_agent_config(self, config: ToolConfig) -> Dict[str, Any]:
        """更新 Agent 設定檔 (config.json)
        
        將新生成的 MCP Tool 設定寫入 claude-mcp-project/config.json，
        使 agent 端能夠使用該工具。
        
        Args:
            config: ToolConfig 物件
            
        Returns:
            結果字典，包含更新結果
        """
        try:
            # 檢查設定檔是否存在
            if not self.agent_config_path.exists():
                return {
                    "success": False,
                    "error": f"Agent 設定檔不存在: {self.agent_config_path}"
                }
            
            # 讀取現有設定
            with open(self.agent_config_path, 'r', encoding='utf-8') as f:
                agent_config = json.load(f)
            
            # 確保 mcpServers 區塊存在
            if "mcpServers" not in agent_config:
                agent_config["mcpServers"] = {}
            
            # 建立新工具的設定
            # 格式：cd ${NCHU_MODULES_PATH} && ${NCHU_MODULES_PATH}/.venv/bin/python 輸出目錄/檔案名稱
            tool_path = f"{config.output_directory}/{config.output_filename}"
            new_server_config = {
                "command": "bash",
                "args": [
                    "-c",
                    f"cd ${{NCHU_MODULES_PATH}} && ${{NCHU_MODULES_PATH}}/.venv/bin/python {config.output_directory}/{config.output_filename}"
                ],
                "description": config.description
            }
            
            # 檢查是否已存在（避免重複）
            server_name = config.mcp_server_name
            already_exists = server_name in agent_config["mcpServers"]
            
            # 寫入設定
            agent_config["mcpServers"][server_name] = new_server_config
            
            # 儲存設定檔
            with open(self.agent_config_path, 'w', encoding='utf-8') as f:
                json.dump(agent_config, f, ensure_ascii=False, indent=2)
            
            return {
                "success": True,
                "config_path": str(self.agent_config_path),
                "server_name": server_name,
                "updated": already_exists,
                "message": f"已{'更新' if already_exists else '新增'} MCP Server 設定: {server_name}"
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"更新 Agent 設定失敗: {str(e)}"
            }


# 初始化生成器
generator = ToolGenerator()
mcp = FastMCP("mcp_tool_generator")


@mcp.tool()
def generate_mcp_tool(config_path: str, dry_run: bool = False) -> str:
    """根據配置檔生成完整的 MCP Tool
    
    讀取指定的 JSON 配置檔，並根據配置生成符合專案架構的 MCP tool 程式碼。
    
    Args:
        config_path: 配置檔案路徑（相對於專案根目錄或絕對路徑）
        dry_run: 若為 True，只回傳生成的程式碼而不寫入檔案 (default: False)
    
    Returns:
        JSON 格式的結果，包含生成的程式碼、檔案路徑等資訊
    """
    try:
        config = generator.parse_config(config_path)
        
        # 先驗證配置
        validation = generator.validate_config(config)
        if not validation["valid"]:
            return json.dumps({
                "success": False,
                "errors": validation["errors"]
            }, ensure_ascii=False, indent=2)
        
        # 生成並寫入
        result = generator.write_tool(config, dry_run=dry_run)
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except FileNotFoundError as e:
        return json.dumps({
            "success": False,
            "error": f"找不到配置檔案: {str(e)}"
        }, ensure_ascii=False, indent=2)
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 格式錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def generate_mcp_tool_from_json(config_json, dry_run: bool = True) -> str:
    """根據 JSON 字串或字典直接生成 MCP Tool
    
    直接接受 JSON 格式的配置字串或字典，並根據配置生成 MCP tool 程式碼。
    
    Args:
        config_json: JSON 格式的配置字串或字典
        dry_run: 若為 True，只回傳生成的程式碼而不寫入檔案 (default: True)
    
    Returns:
        JSON 格式的結果，包含生成的程式碼、檔案路徑等資訊
    """
    try:
        # 如果輸入是字典，直接使用；如果是字串，解析 JSON
        if isinstance(config_json, dict):
            config = generator._parse_config_dict(config_json)
        else:
            config = generator.parse_config_from_string(config_json)
        
        # 先驗證配置
        validation = generator.validate_config(config)
        if not validation["valid"]:
            return json.dumps({
                "success": False,
                "errors": validation["errors"]
            }, ensure_ascii=False, indent=2)
        
        # 生成程式碼
        result = generator.write_tool(config, dry_run=dry_run)
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 格式錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def validate_tool_config(config_path: str) -> str:
    """驗證配置檔格式是否正確
    
    檢查配置檔案是否包含所有必要欄位，以及格式是否符合要求。
    
    Args:
        config_path: 配置檔案路徑（相對於專案根目錄或絕對路徑）
    
    Returns:
        JSON 格式的驗證結果，包含 valid (boolean) 和 errors (list) 欄位
    """
    try:
        config = generator.parse_config(config_path)
        validation = generator.validate_config(config)
        return json.dumps(validation, ensure_ascii=False, indent=2)
        
    except FileNotFoundError as e:
        return json.dumps({
            "valid": False,
            "errors": [f"找不到配置檔案: {str(e)}"]
        }, ensure_ascii=False, indent=2)
    except json.JSONDecodeError as e:
        return json.dumps({
            "valid": False,
            "errors": [f"JSON 格式錯誤: {str(e)}"]
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "valid": False,
            "errors": [str(e)]
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def preview_tool_code(config_path: str) -> str:
    """預覽將生成的程式碼
    
    根據配置檔預覽將生成的 MCP tool 程式碼，不實際寫入檔案。
    
    Args:
        config_path: 配置檔案路徑（相對於專案根目錄或絕對路徑）
    
    Returns:
        生成的 Python 程式碼（字串格式）
    """
    try:
        config = generator.parse_config(config_path)
        code = generator.generate_code(config)
        return code
        
    except Exception as e:
        return json.dumps({
            "error": str(e)
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def list_existing_tools() -> str:
    """列出專案中現有的 MCP Tools
    
    掃描專案目錄，列出所有已存在的 MCP tool 模組。
    
    Returns:
        JSON 格式的工具列表，包含目錄名稱和檔案資訊
    """
    try:
        tools = []
        project_root = generator.project_root
        
        # 搜尋所有 *_tools 目錄
        for item in project_root.iterdir():
            if item.is_dir() and item.name.endswith('_tools'):
                tool_info = {
                    "directory": item.name,
                    "files": []
                }
                
                for py_file in item.glob('*.py'):
                    if not py_file.name.startswith('__'):
                        tool_info["files"].append({
                            "filename": py_file.name,
                            "path": str(py_file.relative_to(project_root))
                        })
                
                if tool_info["files"]:
                    tools.append(tool_info)
        
        return json.dumps({
            "tools": tools,
            "total": len(tools)
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "error": str(e)
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def generate_mcp_tool_from_text(
    text_file_path: str,
    tool_name: str,
    output_directory: str = "",
    description: str = "",
    dry_run: bool = False
) -> str:
    """從純文字檔案自動生成 MCP Tool
    
    讀取指定的純文字檔案，自動解析段落結構，並生成完整的 MCP tool。
    支援 Markdown 標題、編號清單、【】標題等多種格式。
    
    自動產生 4 個標準 tool 函數：
    - {tool_name}_search: 搜尋關鍵字
    - {tool_name}_get_section: 取得特定段落
    - {tool_name}_list_sections: 列出所有段落
    - {tool_name}_get_summary: 取得摘要
    
    Args:
        text_file_path: 純文字檔案路徑（相對於專案根目錄或絕對路徑）
        tool_name: 工具名稱，使用 snake_case（例如：my_sop）
        output_directory: 輸出目錄名稱，預設為 {tool_name}_tools
        description: 工具描述，預設從文字檔標題取得
        dry_run: 若為 True，只回傳生成的程式碼而不寫入檔案 (default: False)
    
    Returns:
        JSON 格式的結果，包含生成的程式碼、檔案路徑、解析結果等資訊
    """
    try:
        # 生成配置
        config, parsed_data, data_path = generator.create_config_from_text(
            text_file_path=text_file_path,
            tool_name=tool_name,
            output_directory=output_directory if output_directory else None,
            description=description if description else None
        )
        
        # 驗證配置
        validation = generator.validate_config(config)
        if not validation["valid"]:
            return json.dumps({
                "success": False,
                "errors": validation["errors"]
            }, ensure_ascii=False, indent=2)
        
        # 生成程式碼
        result = generator.write_tool(config, dry_run=dry_run)
        
        # 儲存解析後的資料為 JSON
        if not dry_run:
            data_dir = generator.project_root / f"data/{tool_name}"
            data_dir.mkdir(parents=True, exist_ok=True)
            data_file = generator.project_root / data_path
            
            with open(data_file, 'w', encoding='utf-8') as f:
                json.dump(parsed_data, f, ensure_ascii=False, indent=2)
            
            result["data_file"] = str(data_file)
            result["parsed_sections"] = len(parsed_data.get("sections", []))
        
        result["parsed_title"] = parsed_data.get("title", "")
        result["section_count"] = len(parsed_data.get("sections", []))
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except FileNotFoundError as e:
        return json.dumps({
            "success": False,
            "error": f"找不到檔案: {str(e)}"
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def parse_text_file(text_file_path: str) -> str:
    """預覽純文字檔案的解析結果
    
    解析純文字檔案，顯示識別出的標題、段落等結構，用於預覽解析結果。
    
    Args:
        text_file_path: 純文字檔案路徑（相對於專案根目錄或絕對路徑）
    
    Returns:
        JSON 格式的解析結果，包含標題、摘要、各段落標題等
    """
    try:
        path = Path(text_file_path)
        if not path.is_absolute():
            path = generator.project_root / path
            
        if not path.exists():
            return json.dumps({
                "success": False,
                "error": f"檔案不存在: {path}"
            }, ensure_ascii=False, indent=2)
        
        parser = TextDataParser.from_file(str(path))
        parsed_data = parser.parse()
        
        # 簡化輸出，只顯示標題列表
        sections_preview = []
        for section in parsed_data.get("sections", []):
            sections_preview.append({
                "heading": section.get("heading", ""),
                "content_length": len(section.get("content", ""))
            })
        
        return json.dumps({
            "success": True,
            "title": parsed_data.get("title", ""),
            "summary_preview": parsed_data.get("summary", "")[:200] + "..." if len(parsed_data.get("summary", "")) > 200 else parsed_data.get("summary", ""),
            "sections": sections_preview,
            "total_sections": len(sections_preview)
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
