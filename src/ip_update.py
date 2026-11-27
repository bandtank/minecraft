import os

import boto3
import dns.resolver

from tools.environment import load_environment, require_setting


def get_public_ip_dns():
  resolver = dns.resolver.Resolver(configure=False)
  resolver.nameservers = ['216.239.32.10']  # ns1.google.com IP address

  answers = resolver.resolve('o-o.myaddr.l.google.com', 'TXT')
  ip_address = answers[0].strings[0].decode('utf-8')
  return ip_address

def get_current_dns_record_ip(domain_name):
  """Queries public DNS to see what IP the domain currently resolves to."""
  try:
    resolver = dns.resolver.Resolver()
    # Using Google's public DNS to ensure we don't hit cached local router DNS
    resolver.nameservers = ['8.8.8.8']
    answers = resolver.resolve(domain_name, 'A')
    return answers[0].to_text().strip()
  except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
    # Return None if the domain doesn't exist yet or has no A record
    return None
  except Exception as e:
    print(f"Warning: Could not resolve current DNS record ({e}). Proceeding with update check.")
    return None

def update_route53_record(hosted_zone_id, domain_name, ttl):
  # 1. Get your actual current public IP address
  current_ip = get_public_ip_dns()
  print(f"Current Home Public IP: {current_ip}")

  # 2. Get the IP currently assigned to your domain name
  existing_dns_ip = get_current_dns_record_ip(domain_name)
  print(f"Current Route53 DNS IP : {existing_dns_ip}")

  # 3. Only update Route 53 if they do not match
  if current_ip == existing_dns_ip:
    print(f"IP match confirmed ({current_ip}). No Route 53 update required.")
    return

  print(f"IP mismatch detected! Updating Route 53...")

  change_batch = {
    'Changes': [{
      'Action': 'UPSERT',
      'ResourceRecordSet': {
        'Name': domain_name,
        'Type': 'A',
        'TTL': ttl,
        'ResourceRecords': [{'Value': current_ip}]
      }
    }]
  }

  session = boto3.Session()
  client = session.client('route53')

  client.change_resource_record_sets(
    HostedZoneId=hosted_zone_id,
    ChangeBatch=change_batch
  )
  print(f"Success: Updated {domain_name} to home IP: {current_ip}")

def main():
  load_environment()
  zone_id = require_setting("ROUTE53_HOSTED_ZONE_ID")
  domain = require_setting("ROUTE53_DOMAIN")
  ttl = int(os.getenv("ROUTE53_TTL", "300"))
  update_route53_record(zone_id, domain, ttl)


if __name__ == "__main__":
  main()
