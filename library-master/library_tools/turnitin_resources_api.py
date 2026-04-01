#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tool that provides NCHU Turnitin resources functionality."""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from mcp.server.fastmcp import FastMCP


class TurnitinResourcesManager:
    """Manager for NCHU Turnitin resources."""

    def __init__(self):
        """Initialize the Turnitin resources manager."""
        self.parent_dir = Path(__file__).parent.parent
        self.data_file_path = self.parent_dir / \
            "data/library/turnitin_resources.json"
        self.resources_data: Dict = {}
        self.load_data()

    def load_data(self) -> bool:
        """Load Turnitin resources data from JSON file.

        Returns:
            bool: True if data loaded successfully, False otherwise.
        """
        try:
            if self.data_file_path.exists():
                with open(self.data_file_path, "r", encoding="utf-8") as f:
                    self.resources_data = json.load(f)
                print("✓ Loaded Turnitin resources data")
                return True
            else:
                print(f"✗ Data file not found: {self.data_file_path}")
                return False
        except Exception as e:
            print(f"✗ Failed to load data: {e}")
            return False

    def list_roles(self) -> Dict[str, Any]:
        """List all available role types (student, instructor, department_administrator).

        Returns:
            Dict[str, Any]: Dictionary containing available roles with their titles.
        """
        turnitin_data = self.resources_data.get("turnitin_resources", {})
        roles = []

        for role_key, role_data in turnitin_data.items():
            roles.append({
                "role_key": role_key,
                "title": role_data.get("title", ""),
                "icon": role_data.get("icon", ""),
                "resource_count": len(role_data.get("resources", []))
            })

        return {
            "total_roles": len(roles),
            "roles": roles
        }

    def get_resources_by_role(self, role: str) -> Dict[str, Any]:
        """Get all resources for a specific role.

        Args:
            role (str): Role type (student, instructor, department_administrator).

        Returns:
            Dict[str, Any]: Dictionary containing all resources for the specified role.
        """
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        if role not in turnitin_data:
            return {
                "error": f"找不到身份類型：{role}",
                "available_roles": list(turnitin_data.keys())
            }

        role_data = turnitin_data[role]
        return {
            "role": role,
            "title": role_data.get("title", ""),
            "icon": role_data.get("icon", ""),
            "total_resources": len(role_data.get("resources", [])),
            "resources": role_data.get("resources", [])
        }

    def search_resources(self, keyword: str, role: Optional[str] = None) -> Dict[str, Any]:
        """Search for resources containing the keyword.

        Args:
            keyword (str): Search keyword.
            role (Optional[str]): Filter by role type (optional).

        Returns:
            Dict[str, Any]: Search results with matched resources.
        """
        results = []
        keyword_lower = keyword.lower()
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        # Filter roles to search
        roles_to_search = [role] if role and role in turnitin_data else turnitin_data.keys()

        for role_key in roles_to_search:
            role_data = turnitin_data.get(role_key, {})
            for resource in role_data.get("resources", []):
                # Search in resource name
                if keyword_lower in resource.get("name", "").lower():
                    results.append({
                        "role": role_key,
                        "role_title": role_data.get("title", ""),
                        "resource": resource
                    })

        return {
            "keyword": keyword,
            "role_filter": role if role else "all",
            "total_results": len(results),
            "results": results
        }

    def get_resource_by_name(self, resource_name: str) -> Dict[str, Any]:
        """Get specific resource by name.

        Args:
            resource_name (str): Resource name.

        Returns:
            Dict[str, Any]: Resource details if found.
        """
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        for role_key, role_data in turnitin_data.items():
            for resource in role_data.get("resources", []):
                if resource.get("name", "") == resource_name:
                    return {
                        "found": True,
                        "role": role_key,
                        "role_title": role_data.get("title", ""),
                        "resource": resource
                    }

        return {
            "found": False,
            "error": f"找不到資源：{resource_name}"
        }

    def get_resources_by_type(self, resource_type: str) -> Dict[str, Any]:
        """Get all resources of a specific type (PDF, Video, Link, Image).

        Args:
            resource_type (str): Resource type.

        Returns:
            Dict[str, Any]: All resources of the specified type.
        """
        results = []
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        for role_key, role_data in turnitin_data.items():
            for resource in role_data.get("resources", []):
                if resource.get("type", "") == resource_type:
                    results.append({
                        "role": role_key,
                        "role_title": role_data.get("title", ""),
                        "resource": resource
                    })

        return {
            "resource_type": resource_type,
            "total_results": len(results),
            "results": results
        }

    def get_all_videos(self) -> Dict[str, Any]:
        """Get all video resources.

        Returns:
            Dict[str, Any]: All video resources across all roles.
        """
        return self.get_resources_by_type("Video")

    def get_all_manuals(self) -> Dict[str, Any]:
        """Get all manual (PDF) resources.

        Returns:
            Dict[str, Any]: All PDF manual resources across all roles.
        """
        return self.get_resources_by_type("PDF")

    def get_new_resources(self) -> Dict[str, Any]:
        """Get all resources marked as new.

        Returns:
            Dict[str, Any]: All resources with is_new flag.
        """
        results = []
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        for role_key, role_data in turnitin_data.items():
            for resource in role_data.get("resources", []):
                if resource.get("is_new", False):
                    results.append({
                        "role": role_key,
                        "role_title": role_data.get("title", ""),
                        "resource": resource
                    })

        return {
            "total_new_resources": len(results),
            "results": results
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics of Turnitin resources.

        Returns:
            Dict[str, Any]: Statistics including total resources, by role, by type.
        """
        turnitin_data = self.resources_data.get("turnitin_resources", {})

        total_resources = 0
        by_role = {}
        by_type = {}
        new_count = 0

        for role_key, role_data in turnitin_data.items():
            resources = role_data.get("resources", [])
            role_count = len(resources)
            total_resources += role_count

            by_role[role_key] = {
                "title": role_data.get("title", ""),
                "count": role_count
            }

            for resource in resources:
                res_type = resource.get("type", "Unknown")
                by_type[res_type] = by_type.get(res_type, 0) + 1

                if resource.get("is_new", False):
                    new_count += 1

        return {
            "total_resources": total_resources,
            "total_roles": len(by_role),
            "new_resources": new_count,
            "by_role": by_role,
            "by_type": by_type
        }


manager = TurnitinResourcesManager()
mcp = FastMCP("nchu_turnitin_resources")


@mcp.tool()
def turnitin_list_roles() -> str:
    """
    List all available Turnitin user role types.

    Returns information about student, instructor, and department administrator roles,
    including their titles and resource counts.
    """
    try:
        result = manager.list_roles()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_get_resources(role: str) -> str:
    """
    Get all Turnitin resources for a specific role.

    Args:
        role: Role type - must be one of:
            - "student": 學生身份
            - "instructor": 教師身份
            - "department_administrator": 系所管理者

    Returns:
        JSON string containing all resources (manuals, videos, guides, etc.)
        for the specified role.

    Example:
        turnitin_get_resources("student")
        turnitin_get_resources("instructor")
    """
    try:
        result = manager.get_resources_by_role(role)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_search_resources(keyword: str, role: str = "") -> str:
    """
    Search for Turnitin resources by keyword.

    Args:
        keyword: Search keyword (searches in resource names)
        role: Optional role filter - "student", "instructor", or "department_administrator"

    Returns:
        JSON string containing matching resources with their role information.

    Example:
        turnitin_search_resources("手冊")
        turnitin_search_resources("video", "student")
    """
    try:
        role_param = role if role else None
        result = manager.search_resources(keyword, role_param)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_get_resource_by_name(resource_name: str) -> str:
    """
    Get specific Turnitin resource by its exact name.

    Args:
        resource_name: Exact name of the resource (e.g., "學生版手冊", "教師版課程影片")

    Returns:
        JSON string containing the resource details including URL, type, and role.

    Example:
        turnitin_get_resource_by_name("學生版手冊")
    """
    try:
        result = manager.get_resource_by_name(resource_name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_get_videos() -> str:
    """
    Get all Turnitin video resources across all roles.

    Returns:
        JSON string containing all video resources with their URLs and role information.
    """
    try:
        result = manager.get_all_videos()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_get_manuals() -> str:
    """
    Get all Turnitin manual (PDF) resources across all roles.

    Returns:
        JSON string containing all PDF manual resources with their URLs and role information.
    """
    try:
        result = manager.get_all_manuals()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_get_new_resources() -> str:
    """
    Get all newly added Turnitin resources (marked with is_new flag).

    Returns:
        JSON string containing all new resources across all roles.
    """
    try:
        result = manager.get_new_resources()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def turnitin_resources_stats() -> str:
    """
    Get statistics about all Turnitin resources.

    Returns:
        JSON string containing statistics including:
        - Total resources count
        - Resources by role
        - Resources by type (PDF, Video, Link, Image)
        - Number of new resources
    """
    try:
        result = manager.get_stats()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
