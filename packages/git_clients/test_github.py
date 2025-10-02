#!/usr/bin/env python3
"""
Advanced test suite for GitHub client
Tests all edge cases, error handling, and complex scenarios
Run from terminal: python advanced_test_github.py
"""

import os
import sys
import time
from github_client import GitHubClient, GitHubClientError
from dotenv import load_dotenv

load_dotenv()


class TestResults:
    """Track test results"""
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.warnings = 0
        self.tests = []
    
    def add_result(self, name, status, message=""):
        self.tests.append({'name': name, 'status': status, 'message': message})
        if status == 'PASS':
            self.passed += 1
        elif status == 'FAIL':
            self.failed += 1
        elif status == 'SKIP':
            self.skipped += 1
        elif status == 'WARN':
            self.warnings += 1
    
    def print_summary(self):
        print("\n" + "=" * 80)
        print("TEST SUMMARY")
        print("=" * 80)
        total = self.passed + self.failed + self.skipped + self.warnings
        print(f"Total Tests: {total}")
        print(f"✅ Passed: {self.passed}")
        print(f"❌ Failed: {self.failed}")
        print(f"⚠️  Warnings: {self.warnings}")
        print(f"⏭️  Skipped: {self.skipped}")
        
        if self.failed > 0:
            print("\n" + "-" * 80)
            print("FAILED TESTS:")
            for test in self.tests:
                if test['status'] == 'FAIL':
                    print(f"  ❌ {test['name']}: {test['message']}")
        
        success_rate = (self.passed / total * 100) if total > 0 else 0
        print(f"\nSuccess Rate: {success_rate:.1f}%")
        print("=" * 80)


def print_test_header(test_num, total, name):
    """Print test header"""
    print(f"\n[{test_num}/{total}] {name}")
    print("-" * 80)


def run_test(results, name, test_func):
    """Run a single test and record results"""
    try:
        test_func()
        results.add_result(name, 'PASS')
        print(f"✅ PASS")
        return True
    except AssertionError as e:
        results.add_result(name, 'FAIL', str(e))
        print(f"❌ FAIL: {e}")
        return False
    except GitHubClientError as e:
        results.add_result(name, 'FAIL', f"GitHubClientError: {e}")
        print(f"❌ FAIL: {e}")
        return False
    except Exception as e:
        results.add_result(name, 'FAIL', f"Unexpected error: {e}")
        print(f"❌ FAIL: Unexpected error - {e}")
        import traceback
        traceback.print_exc()
        return False


class AdvancedGitHubTests:
    """Advanced test suite for GitHub client"""
    
    def __init__(self, client, repo_path, results):
        self.client = client
        self.repo_path = repo_path
        self.results = results
        self.test_branch = "advanced-test-branch"
        self.test_branch_2 = "advanced-test-branch-2"
        self.default_branch = None
        self.created_branches = []
        self.test_files = []
        
    def cleanup(self):
        """Cleanup test artifacts"""
        print("\n" + "=" * 80)
        print("CLEANUP")
        print("=" * 80)
        print("\n⚠️  Manual cleanup required:")
        if self.created_branches:
            print("\n📝 Delete the following test branches:")
            for branch in self.created_branches:
                print(f"   • {branch}")
            print(f"\n   Go to: https://github.com/{self.repo_path}/branches")
            print(f"   Or run: git push origin --delete <branch-name>")
    
    # ==================== INITIALIZATION TESTS ====================
    
    def test_01_client_initialization_with_token(self):
        """Test client initialization with explicit token"""
        print_test_header(1, 40, "Client Initialization with Token")
        token = os.getenv('GITHUB_TOKEN')
        client = GitHubClient(token=token)
        assert client.token == token, "Token not set correctly"
        assert client.api_base_url == "https://api.github.com", "API base URL incorrect"
        print("✅ Client initialized with explicit token")
    
    def test_02_client_initialization_env_var(self):
        """Test client initialization from environment variable"""
        print_test_header(2, 40, "Client Initialization from ENV")
        client = GitHubClient()
        assert client.token is not None, "Token should be loaded from environment"
        print("✅ Client initialized from GITHUB_TOKEN env var")
    
    def test_03_client_initialization_no_token(self):
        """Test client initialization fails without token"""
        print_test_header(3, 40, "Client Initialization Without Token")
        old_token = os.getenv('GITHUB_TOKEN')
        try:
            os.environ.pop('GITHUB_TOKEN', None)
            try:
                GitHubClient()
                raise AssertionError("Should have raised GitHubClientError")
            except GitHubClientError as e:
                assert "Missing GitHub token" in str(e)
                print("✅ Correctly raised error for missing token")
        finally:
            if old_token:
                os.environ['GITHUB_TOKEN'] = old_token
    
    # ==================== REPOSITORY INFO TESTS ====================
    
    def test_04_get_repository_info_valid(self):
        """Test getting repository information"""
        print_test_header(4, 40, "Get Repository Info - Valid Repo")
        info = self.client.get_repository_info(self.repo_path)
        
        assert 'name' in info, "Missing name field"
        assert 'full_name' in info, "Missing full_name field"
        assert 'default_branch' in info, "Missing default_branch field"
        assert 'stars' in info, "Missing stars field"
        assert 'forks' in info, "Missing forks field"
        
        self.default_branch = info['default_branch']
        
        print(f"   Repository: {info['full_name']}")
        print(f"   Default Branch: {info['default_branch']}")
        print(f"   ⭐ Stars: {info['stars']} | 🍴 Forks: {info['forks']}")
    
    def test_05_get_repository_info_invalid_repo(self):
        """Test getting info for non-existent repository"""
        print_test_header(5, 40, "Get Repository Info - Invalid Repo")
        try:
            self.client.get_repository_info("invalid-user-xyz/non-existent-repo-xyz")
            raise AssertionError("Should have raised error for invalid repo")
        except GitHubClientError:
            print("✅ Correctly raised error for invalid repository")
        except Exception as e:
            # HTTP 404 is also acceptable
            if "404" in str(e):
                print("✅ Correctly raised 404 error for invalid repository")
            else:
                raise
    
    def test_06_get_repository_info_invalid_format(self):
        """Test repository path validation"""
        print_test_header(6, 40, "Get Repository Info - Invalid Format")
        try:
            self.client.get_repository_info("invalid-format")
            raise AssertionError("Should have raised error for invalid format")
        except GitHubClientError as e:
            assert "Invalid repo_path format" in str(e)
            print("✅ Correctly validated repo_path format")
    
    # ==================== BRANCH TESTS ====================
    
    def test_07_list_branches(self):
        """Test listing all branches"""
        print_test_header(7, 40, "List Branches")
        branches = self.client.list_branches(self.repo_path)
        
        assert isinstance(branches, list), "Branches should be a list"
        assert len(branches) > 0, "Repository should have at least one branch"
        assert self.default_branch in branches, f"Default branch {self.default_branch} should be in list"
        
        print(f"✅ Found {len(branches)} branches")
        print(f"   Branches: {', '.join(branches[:5])}")
        if len(branches) > 5:
            print(f"   ... and {len(branches) - 5} more")
    
    def test_08_create_branch_success(self):
        """Test creating a new branch"""
        print_test_header(8, 40, "Create Branch - Success")
        
        result = self.client.create_branch(self.repo_path, self.test_branch, self.default_branch)
        self.created_branches.append(self.test_branch)
        
        assert "Successfully created" in result
        
        # Verify branch exists
        branches = self.client.list_branches(self.repo_path)
        assert self.test_branch in branches, "Branch should exist after creation"
        
        print(f"✅ Created branch: {self.test_branch}")
    
    def test_09_create_branch_duplicate(self):
        """Test creating a branch that already exists"""
        print_test_header(9, 40, "Create Branch - Duplicate")
        
        try:
            self.client.create_branch(self.repo_path, self.test_branch, self.default_branch)
            raise AssertionError("Should have raised error for duplicate branch")
        except GitHubClientError as e:
            assert "already exists" in str(e).lower()
            print("✅ Correctly prevented duplicate branch creation")
    
    def test_10_create_branch_invalid_source(self):
        """Test creating branch from non-existent source"""
        print_test_header(10, 40, "Create Branch - Invalid Source")
        
        try:
            self.client.create_branch(self.repo_path, "test-branch-xyz", "non-existent-branch-xyz")
            raise AssertionError("Should have raised error for invalid source branch")
        except GitHubClientError as e:
            assert "not found" in str(e).lower()
            print("✅ Correctly handled invalid source branch")
    
    # ==================== COMMIT HISTORY TESTS ====================
    
    def test_11_get_commit_history_default(self):
        """Test getting commit history from default branch"""
        print_test_header(11, 40, "Get Commit History - Default Branch")
        
        commits = self.client.get_commit_history(self.repo_path, self.default_branch, limit=10)
        
        assert isinstance(commits, list), "Commits should be a list"
        assert len(commits) > 0, "Should have at least one commit"
        
        # Verify commit structure
        commit = commits[0]
        assert 'sha' in commit
        assert 'short_sha' in commit
        assert 'message' in commit
        assert 'author' in commit
        assert 'date' in commit
        assert len(commit['short_sha']) == 7
        
        print(f"✅ Retrieved {len(commits)} commits")
        print(f"   Latest: [{commit['short_sha']}] {commit['message'][:50]}")
    
    def test_12_get_commit_history_custom_limit(self):
        """Test commit history with custom limit"""
        print_test_header(12, 40, "Get Commit History - Custom Limit")
        
        commits = self.client.get_commit_history(self.repo_path, self.default_branch, limit=3)
        
        assert len(commits) <= 3, "Should respect limit parameter"
        print(f"✅ Retrieved {len(commits)} commits (limit=3)")
    
    def test_13_get_commit_history_invalid_ref(self):
        """Test commit history with invalid ref"""
        print_test_header(13, 40, "Get Commit History - Invalid Ref")
        
        try:
            self.client.get_commit_history(self.repo_path, "non-existent-branch-xyz", limit=5)
            raise AssertionError("Should have raised error for invalid ref")
        except Exception as e:
            if "404" in str(e) or "not found" in str(e).lower():
                print("✅ Correctly handled invalid ref")
            else:
                raise
    
    # ==================== FILE OPERATIONS TESTS ====================
    
    def test_14_get_file_content_success(self):
        """Test reading file content"""
        print_test_header(14, 40, "Get File Content - Success")
        
        # Try to read README.md (most repos have this)
        try:
            content = self.client.get_file_content(self.repo_path, "README.md", self.default_branch)
            
            assert isinstance(content, str), "Content should be a string"
            assert len(content) > 0, "Content should not be empty"
            
            lines = content.split('\n')
            print(f"✅ Read README.md ({len(lines)} lines, {len(content)} bytes)")
            print(f"   First line: {lines[0][:60]}")
        except GitHubClientError as e:
            if "not found" in str(e).lower():
                # If README doesn't exist, try other common files
                for filename in [".gitignore", "index.html", "package.json"]:
                    try:
                        content = self.client.get_file_content(self.repo_path, filename, self.default_branch)
                        print(f"✅ Read {filename} ({len(content)} bytes)")
                        return
                    except:
                        continue
                raise AssertionError("Could not find any common files to test with")
            else:
                raise
    
    def test_15_get_file_content_nonexistent(self):
        """Test reading non-existent file"""
        print_test_header(15, 40, "Get File Content - Non-existent File")
        
        try:
            self.client.get_file_content(self.repo_path, "non-existent-file-xyz.txt", self.default_branch)
            raise AssertionError("Should have raised error for non-existent file")
        except GitHubClientError as e:
            assert "not found" in str(e).lower()
            print("✅ Correctly handled non-existent file")
    
    def test_16_get_file_content_directory(self):
        """Test reading directory as file (should fail)"""
        print_test_header(16, 40, "Get File Content - Directory")
        
        # Get repository tree to find a directory
        tree = self.client.get_repository_tree(self.repo_path, self.default_branch, recursive=False)
        dirs = [item for item in tree if item['type'] == 'tree']
        
        if not dirs:
            print("⏭️  SKIP: No directories found in repository root")
            self.results.add_result("Get File Content - Directory", 'SKIP', "No directories found")
            return
        
        try:
            self.client.get_file_content(self.repo_path, dirs[0]['path'], self.default_branch)
            raise AssertionError("Should have raised error when trying to read directory as file")
        except GitHubClientError as e:
            assert "directory" in str(e).lower()
            print(f"✅ Correctly prevented reading directory '{dirs[0]['path']}' as file")
    
    # ==================== REPOSITORY TREE TESTS ====================
    
    def test_17_get_repository_tree_non_recursive(self):
        """Test getting repository tree (non-recursive)"""
        print_test_header(17, 40, "Get Repository Tree - Non-recursive")
        
        tree = self.client.get_repository_tree(self.repo_path, self.default_branch, recursive=False)
        
        assert isinstance(tree, list), "Tree should be a list"
        assert len(tree) > 0, "Tree should not be empty"
        
        # Verify item structure
        item = tree[0]
        assert 'path' in item
        assert 'type' in item
        assert item['type'] in ['blob', 'tree']
        
        files = [i for i in tree if i['type'] == 'blob']
        dirs = [i for i in tree if i['type'] == 'tree']
        
        print(f"✅ Retrieved tree: {len(files)} files, {len(dirs)} directories")
    
    def test_18_get_repository_tree_recursive(self):
        """Test getting repository tree (recursive)"""
        print_test_header(18, 40, "Get Repository Tree - Recursive")
        
        tree = self.client.get_repository_tree(self.repo_path, self.default_branch, recursive=True)
        
        assert isinstance(tree, list), "Tree should be a list"
        
        # Recursive should return more items
        non_recursive = self.client.get_repository_tree(self.repo_path, self.default_branch, recursive=False)
        
        print(f"✅ Non-recursive: {len(non_recursive)} items")
        print(f"✅ Recursive: {len(tree)} items")
        
        if len(tree) < len(non_recursive):
            print("⚠️  Warning: Recursive returned fewer items than non-recursive")
    
    def test_19_get_repository_tree_invalid_ref(self):
        """Test getting tree with invalid ref"""
        print_test_header(19, 40, "Get Repository Tree - Invalid Ref")
        
        try:
            self.client.get_repository_tree(self.repo_path, "non-existent-ref-xyz", recursive=False)
            raise AssertionError("Should have raised error for invalid ref")
        except Exception as e:
            if "404" in str(e) or "not found" in str(e).lower():
                print("✅ Correctly handled invalid ref")
            else:
                raise
    
    # ==================== COMMIT PUSH TESTS ====================
    
    def test_20_push_commit_create_single_file(self):
        """Test pushing a commit with a single new file"""
        print_test_header(20, 40, "Push Commit - Create Single File")
        
        test_file = "test_file_1.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': f"Test file created at {time.time()}\nThis is test content.",
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create test file 1",
            changes
        )
        
        assert commit_sha is not None
        assert len(commit_sha) == 40  # Full SHA length
        
        print(f"✅ Created file and committed: {commit_sha[:7]}")
        
        # Verify file exists
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert "Test file created" in content
        print(f"   Verified file exists and contains correct content")
    
    def test_21_push_commit_create_multiple_files(self):
        """Test pushing a commit with multiple new files"""
        print_test_header(21, 40, "Push Commit - Create Multiple Files")
        
        test_files = ["test_file_2a.txt", "test_file_2b.txt", "test_file_2c.txt"]
        self.test_files.extend(test_files)
        
        changes = [
            {
                'file_path': f,
                'content': f"Content for {f}\nCreated at {time.time()}",
                'action': 'create'
            }
            for f in test_files
        ]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create multiple test files",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Created {len(test_files)} files in single commit: {commit_sha[:7]}")
        
        # Verify all files exist
        for f in test_files:
            content = self.client.get_file_content(self.repo_path, f, self.test_branch)
            assert f"Content for {f}" in content
        print(f"   Verified all {len(test_files)} files exist")
    
    def test_22_push_commit_update_file(self):
        """Test pushing a commit that updates an existing file"""
        print_test_header(22, 40, "Push Commit - Update File")
        
        test_file = "test_file_1.txt"
        updated_content = f"UPDATED content at {time.time()}\nThis file was modified."
        
        changes = [{
            'file_path': test_file,
            'content': updated_content,
            'action': 'create'  # 'create' also works for updates
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Update test file 1",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Updated file: {commit_sha[:7]}")
        
        # Verify content was updated
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert "UPDATED content" in content
        print(f"   Verified file was updated")
    
    def test_23_push_commit_delete_file(self):
        """Test pushing a commit that deletes a file"""
        print_test_header(23, 40, "Push Commit - Delete File")
        
        test_file = "test_file_2a.txt"
        
        changes = [{
            'file_path': test_file,
            'action': 'delete'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Delete test file 2a",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Deleted file: {commit_sha[:7]}")
        
        # Verify file was deleted
        try:
            self.client.get_file_content(self.repo_path, test_file, self.test_branch)
            raise AssertionError("File should have been deleted")
        except GitHubClientError as e:
            assert "not found" in str(e).lower()
            print(f"   Verified file was deleted")
    
    def test_24_push_commit_mixed_operations(self):
        """Test pushing a commit with mixed operations"""
        print_test_header(24, 40, "Push Commit - Mixed Operations")
        
        new_file = "test_file_mixed_new.txt"
        update_file = "test_file_1.txt"
        delete_file = "test_file_2b.txt"
        
        self.test_files.append(new_file)
        
        changes = [
            {
                'file_path': new_file,
                'content': f"New file content at {time.time()}",
                'action': 'create'
            },
            {
                'file_path': update_file,
                'content': f"Updated again at {time.time()}",
                'action': 'create'
            },
            {
                'file_path': delete_file,
                'action': 'delete'
            }
        ]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Mixed operations (create, update, delete)",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Mixed operations commit: {commit_sha[:7]}")
        print(f"   Created: {new_file}")
        print(f"   Updated: {update_file}")
        print(f"   Deleted: {delete_file}")
    
    def test_25_push_commit_nested_directory(self):
        """Test pushing a commit with file in nested directory"""
        print_test_header(25, 40, "Push Commit - Nested Directory")
        
        test_file = "test_dir/subdir/nested_file.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': f"Nested file content at {time.time()}",
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create file in nested directory",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Created nested file: {commit_sha[:7]}")
        
        # Verify file exists
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert "Nested file content" in content
        print(f"   Verified nested file exists")
    
    def test_26_push_commit_invalid_branch(self):
        """Test pushing commit to non-existent branch"""
        print_test_header(26, 40, "Push Commit - Invalid Branch")
        
        changes = [{
            'file_path': 'test.txt',
            'content': 'content',
            'action': 'create'
        }]
        
        try:
            self.client.push_commit(
                self.repo_path,
                "non-existent-branch-xyz",
                "test commit",
                changes
            )
            raise AssertionError("Should have raised error for invalid branch")
        except Exception as e:
            if "404" in str(e) or "not found" in str(e).lower():
                print("✅ Correctly handled invalid branch")
            else:
                raise
    
    # ==================== FILE DIFF TESTS ====================
    
    def test_27_get_file_diff_with_changes(self):
        """Test getting diff between branches with changes"""
        print_test_header(27, 40, "Get File Diff - With Changes")
        
        diff = self.client.get_file_diff(self.repo_path, self.default_branch, self.test_branch)
        
        assert 'files' in diff
        assert 'total_additions' in diff
        assert 'total_deletions' in diff
        assert isinstance(diff['files'], list)
        
        print(f"✅ Diff retrieved:")
        print(f"   Files changed: {len(diff['files'])}")
        print(f"   Total additions: +{diff['total_additions']}")
        print(f"   Total deletions: -{diff['total_deletions']}")
        
        if diff['files']:
            print(f"   Sample changes:")
            for file in diff['files'][:3]:
                print(f"     • {file['filename']} ({file['status']}) +{file['additions']} -{file['deletions']}")
    
    def test_28_get_file_diff_same_branch(self):
        """Test getting diff between same branch (should be empty)"""
        print_test_header(28, 40, "Get File Diff - Same Branch")
        
        diff = self.client.get_file_diff(self.repo_path, self.test_branch, self.test_branch)
        
        assert len(diff['files']) == 0, "Diff between same branch should be empty"
        assert diff['total_additions'] == 0
        assert diff['total_deletions'] == 0
        
        print(f"✅ Correctly returned empty diff for same branch")
    
    def test_29_get_file_diff_invalid_ref(self):
        """Test getting diff with invalid ref"""
        print_test_header(29, 40, "Get File Diff - Invalid Ref")
        
        try:
            self.client.get_file_diff(self.repo_path, "non-existent-ref-xyz", self.test_branch)
            raise AssertionError("Should have raised error for invalid ref")
        except Exception as e:
            if "404" in str(e) or "not found" in str(e).lower():
                print("✅ Correctly handled invalid ref")
            else:
                raise
    
    # ==================== PULL REQUEST TESTS ====================
    
    def test_30_create_pull_request_success(self):
        """Test creating a pull request"""
        print_test_header(30, 40, "Create Pull Request - Success")
        
        # Create a second test branch for PR
        self.client.create_branch(self.repo_path, self.test_branch_2, self.default_branch)
        self.created_branches.append(self.test_branch_2)
        
        # Add a commit to the branch
        changes = [{
            'file_path': 'pr_test_file.txt',
            'content': f"PR test file at {time.time()}",
            'action': 'create'
        }]
        self.test_files.append('pr_test_file.txt')
        
        self.client.push_commit(
            self.repo_path,
            self.test_branch_2,
            "test: Add file for PR test",
            changes
        )
        
        # Create PR
        pr_info = self.client.create_pull_request(
            self.repo_path,
            f"Test PR - {time.time()}",
            "This is an automated test PR. Feel free to close it.",
            self.test_branch_2,
            self.default_branch
        )
        
        assert 'number' in pr_info
        assert 'url' in pr_info
        assert 'state' in pr_info
        
        print(f"✅ Created PR #{pr_info['number']}")
        print(f"   URL: {pr_info['url']}")
        print(f"   State: {pr_info['state']}")
        print(f"   ⚠️  Remember to close this PR manually!")
    
    def test_31_create_pull_request_duplicate(self):
        """Test creating duplicate pull request"""
        print_test_header(31, 40, "Create Pull Request - Duplicate")
        
        try:
            self.client.create_pull_request(
                self.repo_path,
                f"Duplicate Test PR",
                "This should fail",
                self.test_branch_2,
                self.default_branch
            )
            raise AssertionError("Should have raised error for duplicate PR")
        except GitHubClientError as e:
            assert "already exist" in str(e).lower() or "validation error" in str(e).lower()
            print("✅ Correctly prevented duplicate PR creation")
    
    def test_32_create_pull_request_invalid_branch(self):
        """Test creating PR with invalid branch"""
        print_test_header(32, 40, "Create Pull Request - Invalid Branch")
        
        try:
            self.client.create_pull_request(
                self.repo_path,
                "Test PR",
                "This should fail",
                "non-existent-branch-xyz",
                self.default_branch
            )
            raise AssertionError("Should have raised error for invalid branch")
        except Exception as e:
            if "422" in str(e) or "validation" in str(e).lower() or "404" in str(e):
                print("✅ Correctly handled invalid branch")
            else:
                raise
    
    # ==================== EDGE CASES AND ERROR HANDLING ====================
    
    def test_33_large_file_content(self):
        """Test handling large file content"""
        print_test_header(33, 40, "Push Commit - Large File Content")
        
        # Create a large file (1MB of text)
        large_content = "x" * (1024 * 1024)  # 1MB
        test_file = "large_test_file.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': large_content,
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create large file",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Successfully committed large file ({len(large_content)} bytes)")
        
        # Verify we can read it back
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert len(content) == len(large_content)
        print(f"   Successfully read back large file")
    
    def test_34_special_characters_in_content(self):
        """Test handling special characters in file content"""
        print_test_header(34, 40, "Push Commit - Special Characters")
        
        special_content = """
# Special Characters Test
Emoji: 🚀 🎉 ✅ ❌
Unicode: Ñoño, 日本語, 中文, العربية
Symbols: !@#$%^&*()_+-=[]{}|;:'",.<>?/~`
Escape sequences: \n \t \r
Quotes: "double" 'single' `backtick`
"""
        
        test_file = "special_chars.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': special_content,
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Special characters in content",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Committed file with special characters")
        
        # Verify content
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert "🚀" in content
        assert "日本語" in content
        print(f"   Special characters preserved correctly")
    
    def test_35_empty_file_content(self):
        """Test creating empty file"""
        print_test_header(35, 40, "Push Commit - Empty File")
        
        test_file = "empty_file.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': "",
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create empty file",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Successfully committed empty file")
        
        # Verify empty file
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert content == ""
        print(f"   Empty file verified")
    
    def test_36_file_path_with_spaces(self):
        """Test handling file paths with spaces"""
        print_test_header(36, 40, "Push Commit - File Path with Spaces")
        
        test_file = "file with spaces.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': "Content in file with spaces",
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            "test: Create file with spaces in name",
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Committed file with spaces in path")
        
        # Verify file
        content = self.client.get_file_content(self.repo_path, test_file, self.test_branch)
        assert "Content in file with spaces" in content
        print(f"   File with spaces verified")
    
    def test_37_concurrent_branch_operations(self):
        """Test multiple operations on same branch"""
        print_test_header(37, 40, "Concurrent Operations")
        
        # Create multiple files in quick succession
        files = [f"concurrent_{i}.txt" for i in range(3)]
        self.test_files.extend(files)
        
        for i, file in enumerate(files):
            changes = [{
                'file_path': file,
                'content': f"Concurrent file {i}",
                'action': 'create'
            }]
            
            commit_sha = self.client.push_commit(
                self.repo_path,
                self.test_branch,
                f"test: Create concurrent file {i}",
                changes
            )
            assert commit_sha is not None
        
        print(f"✅ Successfully performed {len(files)} consecutive commits")
        
        # Verify all files exist
        for file in files:
            content = self.client.get_file_content(self.repo_path, file, self.test_branch)
            assert "Concurrent file" in content
        print(f"   All files verified")
    
    def test_38_long_commit_message(self):
        """Test commit with very long message"""
        print_test_header(38, 40, "Push Commit - Long Message")
        
        long_message = "test: " + ("A" * 500) + "\n\nThis is a very long commit message. " * 10
        
        test_file = "long_message_test.txt"
        self.test_files.append(test_file)
        
        changes = [{
            'file_path': test_file,
            'content': "Content",
            'action': 'create'
        }]
        
        commit_sha = self.client.push_commit(
            self.repo_path,
            self.test_branch,
            long_message,
            changes
        )
        
        assert commit_sha is not None
        print(f"✅ Committed with long message ({len(long_message)} chars)")
    
    def test_39_get_tree_on_specific_commit(self):
        """Test getting tree using commit SHA instead of branch"""
        print_test_header(39, 40, "Get Repository Tree - Using Commit SHA")
        
        # Get latest commit SHA
        commits = self.client.get_commit_history(self.repo_path, self.test_branch, limit=1)
        commit_sha = commits[0]['sha']
        
        # Get tree using commit SHA
        tree = self.client.get_repository_tree(self.repo_path, commit_sha, recursive=False)
        
        assert isinstance(tree, list)
        assert len(tree) > 0
        
        print(f"✅ Retrieved tree using commit SHA: {commit_sha[:7]}")
        print(f"   Found {len(tree)} items")
    
    def test_40_stress_test_api_rate_limiting(self):
        """Test behavior under rapid API calls"""
        print_test_header(40, 40, "Stress Test - API Rate Limiting")
        
        start_time = time.time()
        successful_calls = 0
        
        # Make rapid API calls
        for i in range(10):
            try:
                branches = self.client.list_branches(self.repo_path)
                successful_calls += 1
            except Exception as e:
                if "rate limit" in str(e).lower():
                    print(f"⚠️  Hit rate limit after {successful_calls} calls")
                    break
                else:
                    raise
        
        elapsed = time.time() - start_time
        
        print(f"✅ Completed {successful_calls}/10 rapid API calls in {elapsed:.2f}s")
        print(f"   Average: {elapsed/successful_calls:.2f}s per call")


def main():
    """Main test runner"""
    print("\n" + "=" * 80)
    print("ADVANCED GITHUB CLIENT TEST SUITE")
    print("=" * 80)
    
    # Check environment
    token = os.getenv('GITHUB_TOKEN')
    repo_owner = os.getenv('REPO_OWNER')
    repo_name = os.getenv('REPO_NAME')
    
    if not token:
        print("\n❌ ERROR: GITHUB_TOKEN environment variable not set!")
        print("\nTo set it, run:")
        print("  export GITHUB_TOKEN='your_token_here'")
        return False
    
    if not repo_owner or not repo_name:
        print("\n❌ ERROR: REPO_OWNER or REPO_NAME not set!")
        print("\nTo set them, run:")
        print("  export REPO_OWNER='your_username'")
        print("  export REPO_NAME='your_repository'")
        return False
    
    repo_path = f"{repo_owner}/{repo_name}"
    print(f"\n📦 Testing with repository: {repo_path}")
    print(f"🔑 Token: {token[:10]}...{token[-4:]}")
    
    # Initialize
    try:
        client = GitHubClient(token=token)
        print("✅ Client initialized successfully")
    except Exception as e:
        print(f"❌ Failed to initialize client: {e}")
        return False
    
    results = TestResults()
    tests = AdvancedGitHubTests(client, repo_path, results)
    
    # Run all tests
    test_methods = [
        (tests.test_01_client_initialization_with_token, "Client Initialization with Token"),
        (tests.test_02_client_initialization_env_var, "Client Initialization from ENV"),
        (tests.test_03_client_initialization_no_token, "Client Initialization Without Token"),
        (tests.test_04_get_repository_info_valid, "Get Repository Info - Valid Repo"),
        (tests.test_05_get_repository_info_invalid_repo, "Get Repository Info - Invalid Repo"),
        (tests.test_06_get_repository_info_invalid_format, "Get Repository Info - Invalid Format"),
        (tests.test_07_list_branches, "List Branches"),
        (tests.test_08_create_branch_success, "Create Branch - Success"),
        (tests.test_09_create_branch_duplicate, "Create Branch - Duplicate"),
        (tests.test_10_create_branch_invalid_source, "Create Branch - Invalid Source"),
        (tests.test_11_get_commit_history_default, "Get Commit History - Default Branch"),
        (tests.test_12_get_commit_history_custom_limit, "Get Commit History - Custom Limit"),
        (tests.test_13_get_commit_history_invalid_ref, "Get Commit History - Invalid Ref"),
        (tests.test_14_get_file_content_success, "Get File Content - Success"),
        (tests.test_15_get_file_content_nonexistent, "Get File Content - Non-existent File"),
        (tests.test_16_get_file_content_directory, "Get File Content - Directory"),
        (tests.test_17_get_repository_tree_non_recursive, "Get Repository Tree - Non-recursive"),
        (tests.test_18_get_repository_tree_recursive, "Get Repository Tree - Recursive"),
        (tests.test_19_get_repository_tree_invalid_ref, "Get Repository Tree - Invalid Ref"),
        (tests.test_20_push_commit_create_single_file, "Push Commit - Create Single File"),
        (tests.test_21_push_commit_create_multiple_files, "Push Commit - Create Multiple Files"),
        (tests.test_22_push_commit_update_file, "Push Commit - Update File"),
        (tests.test_23_push_commit_delete_file, "Push Commit - Delete File"),
        (tests.test_24_push_commit_mixed_operations, "Push Commit - Mixed Operations"),
        (tests.test_25_push_commit_nested_directory, "Push Commit - Nested Directory"),
        (tests.test_26_push_commit_invalid_branch, "Push Commit - Invalid Branch"),
        (tests.test_27_get_file_diff_with_changes, "Get File Diff - With Changes"),
        (tests.test_28_get_file_diff_same_branch, "Get File Diff - Same Branch"),
        (tests.test_29_get_file_diff_invalid_ref, "Get File Diff - Invalid Ref"),
        (tests.test_30_create_pull_request_success, "Create Pull Request - Success"),
        (tests.test_31_create_pull_request_duplicate, "Create Pull Request - Duplicate"),
        (tests.test_32_create_pull_request_invalid_branch, "Create Pull Request - Invalid Branch"),
        (tests.test_33_large_file_content, "Push Commit - Large File Content"),
        (tests.test_34_special_characters_in_content, "Push Commit - Special Characters"),
        (tests.test_35_empty_file_content, "Push Commit - Empty File"),
        (tests.test_36_file_path_with_spaces, "Push Commit - File Path with Spaces"),
        (tests.test_37_concurrent_branch_operations, "Concurrent Operations"),
        (tests.test_38_long_commit_message, "Push Commit - Long Message"),
        (tests.test_39_get_tree_on_specific_commit, "Get Repository Tree - Using Commit SHA"),
        (tests.test_40_stress_test_api_rate_limiting, "Stress Test - API Rate Limiting"),
    ]
    
    print("\n" + "=" * 80)
    print("RUNNING TESTS")
    print("=" * 80)
    
    for test_func, test_name in test_methods:
        run_test(results, test_name, test_func)
        time.sleep(0.5)  # Small delay to avoid rate limiting
    
    # Cleanup
    tests.cleanup()
    
    # Print summary
    results.print_summary()
    
    return results.failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)