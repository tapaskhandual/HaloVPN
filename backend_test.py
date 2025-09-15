#!/usr/bin/env python3
"""
HaloVPN Backend API Test Suite
Tests all backend endpoints for the VPN application
"""

import requests
import json
import time
from datetime import datetime
from typing import Dict, List, Optional

# Configuration
BASE_URL = "https://secure-tunnel-41.preview.emergentagent.com/api"
TIMEOUT = 30

class HaloVPNTester:
    def __init__(self):
        self.base_url = BASE_URL
        self.session = requests.Session()
        self.session.timeout = TIMEOUT
        self.test_results = []
        self.created_sessions = []  # Track sessions for cleanup
        
    def log_test(self, test_name: str, success: bool, message: str, details: Dict = None):
        """Log test results"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "details": details or {}
        }
        self.test_results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        if details:
            print(f"   Details: {json.dumps(details, indent=2)}")
        print()

    def test_health_check(self):
        """Test GET /api/health endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/health")
            
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "healthy" and data.get("service") == "HaloVPN API":
                    self.log_test("Health Check", True, "API is healthy", data)
                    return True
                else:
                    self.log_test("Health Check", False, "Invalid health response format", data)
                    return False
            else:
                self.log_test("Health Check", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Health Check", False, f"Request failed: {str(e)}")
            return False

    def test_get_servers(self):
        """Test GET /api/servers endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/servers")
            
            if response.status_code == 200:
                servers = response.json()
                
                if not isinstance(servers, list):
                    self.log_test("Get Servers", False, "Response is not a list", {"response": servers})
                    return False, []
                
                if len(servers) != 10:
                    self.log_test("Get Servers", False, f"Expected 10 servers, got {len(servers)}", {"count": len(servers)})
                    return False, servers
                
                # Validate server structure
                required_fields = ["id", "country", "city", "flag", "signal", "premium", "load"]
                for i, server in enumerate(servers):
                    for field in required_fields:
                        if field not in server:
                            self.log_test("Get Servers", False, f"Server {i} missing field: {field}", server)
                            return False, servers
                
                # Check for expected countries
                countries = [server["country"] for server in servers]
                expected_countries = ["United States", "United Kingdom", "Germany", "France", "Canada", "Japan", "Singapore", "Australia", "Netherlands"]
                
                for country in expected_countries:
                    if country not in countries:
                        self.log_test("Get Servers", False, f"Missing expected country: {country}", {"countries": countries})
                        return False, servers
                
                self.log_test("Get Servers", True, f"Successfully retrieved {len(servers)} servers", {
                    "server_count": len(servers),
                    "countries": list(set(countries))
                })
                return True, servers
                
            else:
                self.log_test("Get Servers", False, f"HTTP {response.status_code}: {response.text}")
                return False, []
                
        except Exception as e:
            self.log_test("Get Servers", False, f"Request failed: {str(e)}")
            return False, []

    def test_get_server_by_id(self, server_id: str):
        """Test GET /api/servers/{server_id} endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/servers/{server_id}")
            
            if response.status_code == 200:
                server = response.json()
                
                if server.get("id") != server_id:
                    self.log_test("Get Server by ID", False, f"Server ID mismatch: expected {server_id}, got {server.get('id')}", server)
                    return False
                
                required_fields = ["id", "country", "city", "flag", "signal", "premium", "load"]
                for field in required_fields:
                    if field not in server:
                        self.log_test("Get Server by ID", False, f"Server missing field: {field}", server)
                        return False
                
                self.log_test("Get Server by ID", True, f"Successfully retrieved server: {server['country']} - {server['city']}", server)
                return True
                
            elif response.status_code == 404:
                self.log_test("Get Server by ID", False, f"Server not found: {server_id}")
                return False
            else:
                self.log_test("Get Server by ID", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Get Server by ID", False, f"Request failed: {str(e)}")
            return False

    def test_start_session(self, server_id: str, server_country: str, server_city: str):
        """Test POST /api/sessions endpoint"""
        try:
            session_data = {
                "server_id": server_id,
                "server_country": server_country,
                "server_city": server_city
            }
            
            response = self.session.post(f"{self.base_url}/sessions", json=session_data)
            
            if response.status_code == 200:
                session = response.json()
                
                required_fields = ["id", "user_id", "server_id", "server_country", "server_city", "start_time", "is_active"]
                for field in required_fields:
                    if field not in session:
                        self.log_test("Start Session", False, f"Session missing field: {field}", session)
                        return False, None
                
                if not session["is_active"]:
                    self.log_test("Start Session", False, "New session should be active", session)
                    return False, None
                
                if session["server_id"] != server_id:
                    self.log_test("Start Session", False, f"Server ID mismatch: expected {server_id}, got {session['server_id']}", session)
                    return False, None
                
                self.created_sessions.append(session["id"])
                self.log_test("Start Session", True, f"Successfully started session for {server_country} - {server_city}", {
                    "session_id": session["id"],
                    "server": f"{server_country} - {server_city}"
                })
                return True, session
                
            else:
                self.log_test("Start Session", False, f"HTTP {response.status_code}: {response.text}")
                return False, None
                
        except Exception as e:
            self.log_test("Start Session", False, f"Request failed: {str(e)}")
            return False, None

    def test_get_active_session(self):
        """Test GET /api/sessions/active endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/sessions/active")
            
            if response.status_code == 200:
                session = response.json()
                
                if session is None:
                    self.log_test("Get Active Session", True, "No active session found", {"session": None})
                    return True, None
                
                if not session.get("is_active"):
                    self.log_test("Get Active Session", False, "Active session endpoint returned inactive session", session)
                    return False, session
                
                required_fields = ["id", "user_id", "server_id", "server_country", "server_city", "start_time", "is_active"]
                for field in required_fields:
                    if field not in session:
                        self.log_test("Get Active Session", False, f"Active session missing field: {field}", session)
                        return False, session
                
                self.log_test("Get Active Session", True, f"Found active session for {session['server_country']} - {session['server_city']}", {
                    "session_id": session["id"],
                    "server": f"{session['server_country']} - {session['server_city']}"
                })
                return True, session
                
            else:
                self.log_test("Get Active Session", False, f"HTTP {response.status_code}: {response.text}")
                return False, None
                
        except Exception as e:
            self.log_test("Get Active Session", False, f"Request failed: {str(e)}")
            return False, None

    def test_update_session(self, session_id: str):
        """Test PUT /api/sessions/{session_id} endpoint"""
        try:
            # Update with some data usage
            update_data = {
                "data_used_mb": 150
            }
            
            response = self.session.put(f"{self.base_url}/sessions/{session_id}", json=update_data)
            
            if response.status_code == 200:
                session = response.json()
                
                if session["data_used_mb"] != 150:
                    self.log_test("Update Session", False, f"Data usage not updated: expected 150, got {session['data_used_mb']}", session)
                    return False
                
                self.log_test("Update Session", True, f"Successfully updated session data usage to 150 MB", {
                    "session_id": session_id,
                    "data_used_mb": session["data_used_mb"]
                })
                return True
                
            elif response.status_code == 404:
                self.log_test("Update Session", False, f"Session not found: {session_id}")
                return False
            else:
                self.log_test("Update Session", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Update Session", False, f"Request failed: {str(e)}")
            return False

    def test_end_session(self, session_id: str):
        """Test DELETE /api/sessions/{session_id} endpoint"""
        try:
            response = self.session.delete(f"{self.base_url}/sessions/{session_id}")
            
            if response.status_code == 200:
                result = response.json()
                
                if "message" not in result:
                    self.log_test("End Session", False, "Missing success message in response", result)
                    return False
                
                # Verify session is no longer active
                time.sleep(1)  # Brief delay to ensure update is processed
                active_response = self.session.get(f"{self.base_url}/sessions/active")
                if active_response.status_code == 200:
                    active_session = active_response.json()
                    if active_session and active_session.get("id") == session_id:
                        self.log_test("End Session", False, "Session still active after deletion", active_session)
                        return False
                
                self.log_test("End Session", True, f"Successfully ended session", {
                    "session_id": session_id,
                    "message": result.get("message")
                })
                return True
                
            elif response.status_code == 404:
                self.log_test("End Session", False, f"Session not found: {session_id}")
                return False
            else:
                self.log_test("End Session", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("End Session", False, f"Request failed: {str(e)}")
            return False

    def test_get_all_sessions(self):
        """Test GET /api/sessions endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/sessions")
            
            if response.status_code == 200:
                sessions = response.json()
                
                if not isinstance(sessions, list):
                    self.log_test("Get All Sessions", False, "Response is not a list", {"response": sessions})
                    return False
                
                # Validate session structure if sessions exist
                if sessions:
                    required_fields = ["id", "user_id", "server_id", "server_country", "server_city", "start_time"]
                    for i, session in enumerate(sessions):
                        for field in required_fields:
                            if field not in session:
                                self.log_test("Get All Sessions", False, f"Session {i} missing field: {field}", session)
                                return False
                
                self.log_test("Get All Sessions", True, f"Successfully retrieved {len(sessions)} sessions", {
                    "session_count": len(sessions)
                })
                return True
                
            else:
                self.log_test("Get All Sessions", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Get All Sessions", False, f"Request failed: {str(e)}")
            return False

    def test_get_stats(self):
        """Test GET /api/stats endpoint"""
        try:
            response = self.session.get(f"{self.base_url}/stats")
            
            if response.status_code == 200:
                stats = response.json()
                
                required_fields = ["total_sessions", "total_duration_seconds", "total_data_used_mb", "most_used_country", "average_session_duration"]
                for field in required_fields:
                    if field not in stats:
                        self.log_test("Get Stats", False, f"Stats missing field: {field}", stats)
                        return False
                
                # Validate data types
                if not isinstance(stats["total_sessions"], int):
                    self.log_test("Get Stats", False, "total_sessions should be integer", stats)
                    return False
                
                if not isinstance(stats["total_duration_seconds"], int):
                    self.log_test("Get Stats", False, "total_duration_seconds should be integer", stats)
                    return False
                
                if not isinstance(stats["total_data_used_mb"], int):
                    self.log_test("Get Stats", False, "total_data_used_mb should be integer", stats)
                    return False
                
                if not isinstance(stats["average_session_duration"], (int, float)):
                    self.log_test("Get Stats", False, "average_session_duration should be number", stats)
                    return False
                
                self.log_test("Get Stats", True, "Successfully retrieved connection statistics", stats)
                return True
                
            else:
                self.log_test("Get Stats", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Get Stats", False, f"Request failed: {str(e)}")
            return False

    def test_session_lifecycle(self):
        """Test complete session lifecycle: start -> update -> end"""
        print("🔄 Testing complete session lifecycle...")
        
        # First get servers to use for testing
        success, servers = self.test_get_servers()
        if not success or not servers:
            self.log_test("Session Lifecycle", False, "Cannot test lifecycle without servers")
            return False
        
        # Use first server for testing
        test_server = servers[0]
        
        # 1. Start session
        success, session = self.test_start_session(
            test_server["id"], 
            test_server["country"], 
            test_server["city"]
        )
        if not success:
            return False
        
        # 2. Verify active session
        success, active_session = self.test_get_active_session()
        if not success or not active_session:
            self.log_test("Session Lifecycle", False, "No active session found after starting")
            return False
        
        if active_session["id"] != session["id"]:
            self.log_test("Session Lifecycle", False, "Active session ID doesn't match started session")
            return False
        
        # 3. Update session
        success = self.test_update_session(session["id"])
        if not success:
            return False
        
        # 4. End session
        success = self.test_end_session(session["id"])
        if not success:
            return False
        
        # 5. Verify no active session
        success, active_session = self.test_get_active_session()
        if not success:
            return False
        
        if active_session is not None:
            self.log_test("Session Lifecycle", False, "Active session still exists after ending")
            return False
        
        self.log_test("Session Lifecycle", True, "Complete session lifecycle test passed")
        return True

    def test_single_active_session_constraint(self):
        """Test that only one active session can exist at a time"""
        print("🔄 Testing single active session constraint...")
        
        # Get servers for testing
        success, servers = self.test_get_servers()
        if not success or len(servers) < 2:
            self.log_test("Single Active Session", False, "Need at least 2 servers for this test")
            return False
        
        # Start first session
        server1 = servers[0]
        success1, session1 = self.test_start_session(server1["id"], server1["country"], server1["city"])
        if not success1:
            return False
        
        # Start second session (should deactivate first)
        server2 = servers[1]
        success2, session2 = self.test_start_session(server2["id"], server2["country"], server2["city"])
        if not success2:
            return False
        
        # Check active session - should be the second one
        success, active_session = self.test_get_active_session()
        if not success:
            return False
        
        if not active_session or active_session["id"] != session2["id"]:
            self.log_test("Single Active Session", False, "Second session should be the active one")
            return False
        
        # Clean up
        self.test_end_session(session2["id"])
        
        self.log_test("Single Active Session", True, "Only one active session constraint works correctly")
        return True

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting HaloVPN Backend API Tests")
        print("=" * 50)
        
        # Basic endpoint tests
        self.test_health_check()
        
        # Server management tests
        success, servers = self.test_get_servers()
        if success and servers:
            # Test getting specific server
            self.test_get_server_by_id(servers[0]["id"])
        
        # Session management tests
        self.test_get_all_sessions()
        self.test_get_stats()
        
        # Complex workflow tests
        self.test_session_lifecycle()
        self.test_single_active_session_constraint()
        
        # Summary
        print("=" * 50)
        print("📊 TEST SUMMARY")
        print("=" * 50)
        
        passed = sum(1 for result in self.test_results if result["success"])
        total = len(self.test_results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        if total - passed > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['message']}")
        
        return passed == total

if __name__ == "__main__":
    tester = HaloVPNTester()
    success = tester.run_all_tests()
    
    if success:
        print("\n🎉 All tests passed!")
        exit(0)
    else:
        print("\n💥 Some tests failed!")
        exit(1)