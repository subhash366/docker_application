"""
FTP/SFTP Utilities
Helper functions for file transfer operations.
"""
import os
from ftplib import FTP
from pathlib import Path
from typing import List, Optional
import fnmatch

from core.logger import get_logger


class FTPClient:
    """
    FTP client for fetching files from FTP servers.
    """
    
    def __init__(
        self,
        host: str,
        port: int = 21,
        username: str = "",
        password: str = "",
        passive: bool = True
    ):
        """
        Initialize FTP client.
        
        Args:
            host: FTP server hostname
            port: FTP port (default 21)
            username: FTP username
            password: FTP password
            passive: Use passive mode
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.passive = passive
        self.logger = get_logger(__name__)
        
        self.ftp: Optional[FTP] = None
        
    def connect(self):
        """Connect to FTP server."""
        self.logger.info(f"Connecting to FTP server: {self.host}:{self.port}")
        
        self.ftp = FTP()
        self.ftp.connect(self.host, self.port)
        self.ftp.login(self.username, self.password)
        self.ftp.set_pasv(self.passive)
        
        self.logger.info("FTP connection established")
        
    def disconnect(self):
        """Disconnect from FTP server."""
        if self.ftp:
            try:
                self.ftp.quit()
            except Exception:
                self.ftp.close()
            self.ftp = None
            self.logger.info("FTP connection closed")
            
    def list_files(self, path: str, pattern: str = "*") -> List[str]:
        """
        List files in a directory matching a pattern.
        
        Args:
            path: Directory path
            pattern: Filename pattern (glob style)
            
        Returns:
            List of file paths
        """
        if not self.ftp:
            raise Exception("Not connected to FTP server")
            
        self.ftp.cwd(path)
        files = self.ftp.nlst()
        
        # Filter by pattern
        matching = [f for f in files if fnmatch.fnmatch(f, pattern)]
        
        # Return full paths
        return [f"{path}/{f}" if not path.endswith('/') else f"{path}{f}" for f in matching]
        
    def download_file(self, remote_path: str, local_dir: str) -> str:
        """
        Download a file from FTP server.
        
        Args:
            remote_path: Remote file path
            local_dir: Local directory to save file
            
        Returns:
            Local file path
        """
        if not self.ftp:
            raise Exception("Not connected to FTP server")
            
        local_path = Path(local_dir) / Path(remote_path).name
        local_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.logger.info(f"Downloading: {remote_path} -> {local_path}")
        
        with open(local_path, 'wb') as f:
            self.ftp.retrbinary(f'RETR {remote_path}', f.write)
            
        return str(local_path)
        
    def delete_file(self, remote_path: str):
        """Delete a file from FTP server."""
        if not self.ftp:
            raise Exception("Not connected to FTP server")
            
        self.ftp.delete(remote_path)
        self.logger.info(f"Deleted remote file: {remote_path}")
        
    def move_file(self, from_path: str, to_path: str):
        """Move/rename a file on FTP server."""
        if not self.ftp:
            raise Exception("Not connected to FTP server")
            
        self.ftp.rename(from_path, to_path)
        self.logger.info(f"Moved remote file: {from_path} -> {to_path}")


class SFTPClient:
    """
    SFTP client for secure file transfers.
    Uses paramiko for SSH/SFTP operations.
    """
    
    def __init__(
        self,
        host: str,
        port: int = 22,
        username: str = "",
        password: str = "",
        key_file: str = None
    ):
        """
        Initialize SFTP client.
        
        Args:
            host: SFTP server hostname
            port: SFTP port (default 22)
            username: SFTP username
            password: SFTP password
            key_file: Path to private key file (optional)
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.key_file = key_file
        self.logger = get_logger(__name__)
        
        self.transport = None
        self.sftp = None
        
    def connect(self):
        """Connect to SFTP server."""
        import paramiko
        
        self.logger.info(f"Connecting to SFTP server: {self.host}:{self.port}")
        
        self.transport = paramiko.Transport((self.host, self.port))
        
        if self.key_file:
            key = paramiko.RSAKey.from_private_key_file(self.key_file)
            self.transport.connect(username=self.username, pkey=key)
        else:
            self.transport.connect(username=self.username, password=self.password)
            
        self.sftp = paramiko.SFTPClient.from_transport(self.transport)
        self.logger.info("SFTP connection established")
        
    def disconnect(self):
        """Disconnect from SFTP server."""
        if self.sftp:
            self.sftp.close()
        if self.transport:
            self.transport.close()
        self.sftp = None
        self.transport = None
        self.logger.info("SFTP connection closed")
        
    def list_files(self, path: str, pattern: str = "*") -> List[str]:
        """List files in a directory matching a pattern."""
        if not self.sftp:
            raise Exception("Not connected to SFTP server")
            
        files = self.sftp.listdir(path)
        matching = [f for f in files if fnmatch.fnmatch(f, pattern)]
        
        return [f"{path}/{f}" if not path.endswith('/') else f"{path}{f}" for f in matching]
        
    def download_file(self, remote_path: str, local_dir: str) -> str:
        """Download a file from SFTP server."""
        if not self.sftp:
            raise Exception("Not connected to SFTP server")
            
        local_path = Path(local_dir) / Path(remote_path).name
        local_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.logger.info(f"Downloading: {remote_path} -> {local_path}")
        self.sftp.get(remote_path, str(local_path))
        
        return str(local_path)
