'use strict';

const fs = require('fs');
const path = require('path');

const QUARKUS_PLATFORM = '3.39.1';
const GROUP_ID = 'io.camelx.templates';
const VERSION = '1.0.0';
const OUTPUT_TIMESTAMP = '2026-11-26T00:00:00Z';
const JAVA_RELEASE = '21';
// Quarkus Jib picks its base image from the version of the compiled classes; the routes are
// YAML, so there are none and it would take Java 17. The Java 21 image is named instead.
const BASE_JVM_IMAGE = 'registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24';

// The container image is built by Quarkus with Jib, as the Dokploy build type `jib` does:
// `mvn package -Dquarkus.container-image.build=true`. Without that property it does nothing.
const IMAGE = [['io.quarkus', 'quarkus-container-image-jib']];

const OBSERVABILITY = [
  ['org.apache.camel.quarkus', 'camel-quarkus-opentelemetry2'],
  ['org.apache.camel.quarkus', 'camel-quarkus-micrometer'],
  ['io.quarkus', 'quarkus-micrometer-opentelemetry'],
  ['io.quarkus', 'quarkus-logging-json'],
  // Answers the health probes of the platform on port 9876, apart from the port of the routes.
  ['org.apache.camel.quarkus', 'camel-quarkus-observability-services'],
];

const dependency = ([groupId, artifactId, version]) => `    <dependency>
      <groupId>${groupId}</groupId>
      <artifactId>${artifactId}</artifactId>${version ? `
      <version>${version}</version>` : ''}
    </dependency>`;

function camel(name) {
  return ['org.apache.camel.quarkus', `camel-quarkus-${name}`];
}

function pom(artifactId, components, extra = []) {
  const dependencies = [...OBSERVABILITY, ...components.map(camel), ...extra, camel('yaml-dsl'), ...IMAGE];
  return `<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>${GROUP_ID}</groupId>
  <artifactId>${artifactId}</artifactId>
  <version>${VERSION}</version>
  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>${JAVA_RELEASE}</maven.compiler.release>
    <quarkus.package.jar.type>fast-jar</quarkus.package.jar.type>
    <quarkus.jib.base-jvm-image>${BASE_JVM_IMAGE}</quarkus.jib.base-jvm-image>
    <project.build.outputTimestamp>${OUTPUT_TIMESTAMP}</project.build.outputTimestamp>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.quarkus.platform</groupId>
        <artifactId>quarkus-camel-bom</artifactId>
        <version>${QUARKUS_PLATFORM}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>io.quarkus.platform</groupId>
        <artifactId>quarkus-bom</artifactId>
        <version>${QUARKUS_PLATFORM}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <dependencies>
${dependencies.map(dependency).join('\n')}
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>io.quarkus</groupId>
        <artifactId>quarkus-maven-plugin</artifactId>
        <version>${QUARKUS_PLATFORM}</version>
        <extensions>true</extensions>
        <executions>
          <execution>
            <id>build-integration</id>
            <goals>
              <goal>build</goal>
            </goals>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
`;
}

const TITLES = {
  'blank': 'Blank Integration',
  'rest-to-https': 'REST API over an HTTPS Backend',
  'timer-http-to-kafka': 'Scheduled HTTPS Poll to Kafka',
  'csv-to-database': 'CSV Files to PostgreSQL',
  'kafka-to-https': 'Kafka Records to an HTTPS Service',
  'sftp-to-sftp': 'SFTP to SFTP File Transfer',
  'order-intake-api': 'Order Intake API with Transactional Outbox',
  'cdc-postgres-to-kafka': 'PostgreSQL Change Data Capture to Kafka',
  'partner-files-s3': 'Partner Files from S3, per Warehouse',
  'price-aggregator-api': 'Supplier Price Aggregator API',
  'soap-to-rest-facade': 'REST Facade over a Legacy SOAP Service',
  'lead-capture-api': 'CRM Lead Capture API',
  'contacts-db-to-crm': 'Customer Database to CRM Sync',
  'crm-webhook-to-kafka': 'CRM Webhooks to Kafka',
  'deal-won-to-erp': 'Won CRM Deal to ERP Invoice',
  'crm-export-to-s3': 'Nightly CRM Export to S3',
  'ubl-invoice-to-erp': 'UBL E-Invoices to the ERP',
  'large-xml-feed-to-kafka': 'Large XML Product Feed to Kafka',
  'payment-file-iso20022': 'SEPA Payment File (ISO 20022 pain.001)',
  'xml-content-router': 'XML Document Router by Type and Version',
  'canonical-order-hub': 'E-Commerce Orders to a Canonical Model',
  'salesforce-cdc-to-kafka': 'Salesforce Change Data Capture to Kafka',
  'erp-to-salesforce-bulk-upsert': 'ERP Accounts to Salesforce, Bulk API 2.0',
  'as2-inbound-edi-to-kafka': 'AS2 Inbound EDI Messages to Kafka',
  'kafka-to-as2-outbound': 'Documents to Partners over AS2',
  'directory-lookup-api': 'LDAP Directory Lookup API',
  'hr-to-ldap-provisioning': 'HR Joiners, Movers and Leavers to LDAP',
  'kafka-to-snowflake': 'Kafka Events to Snowflake, Micro-Batches',
  'snowflake-to-salesforce': 'Snowflake Scores to Salesforce (Reverse ETL)',
};

// The family each template belongs to: the template selection groups on it, and the sections of
// the Camel X Template Reference follow it.
const CATEGORIES = {
  'APIs': ['rest-to-https', 'order-intake-api', 'price-aggregator-api', 'soap-to-rest-facade'],
  'Events and messaging': ['timer-http-to-kafka', 'kafka-to-https', 'cdc-postgres-to-kafka'],
  'Files and transfers': ['csv-to-database', 'sftp-to-sftp', 'partner-files-s3'],
  'CRM': ['lead-capture-api', 'contacts-db-to-crm', 'crm-webhook-to-kafka', 'deal-won-to-erp', 'crm-export-to-s3'],
  'XML and JSONata': ['ubl-invoice-to-erp', 'large-xml-feed-to-kafka', 'payment-file-iso20022', 'xml-content-router', 'canonical-order-hub'],
  'Salesforce': ['salesforce-cdc-to-kafka', 'erp-to-salesforce-bulk-upsert'],
  'B2B and EDI': ['as2-inbound-edi-to-kafka', 'kafka-to-as2-outbound'],
  'Identity and directory': ['directory-lookup-api', 'hr-to-ldap-provisioning'],
  'Data warehouse': ['kafka-to-snowflake', 'snowflake-to-salesforce'],
};

// Blank belongs to no family: the template selection shows it apart.
function categoryOf(name) {
  if (name === 'blank') return undefined;
  const found = Object.entries(CATEGORIES).find(([, names]) => names.includes(name));
  if (!found) throw new Error(`no category for ${name}`);
  return found[0];
}

function camelJson(name, dependencies) {
  return JSON.stringify({
    name,
    title: TITLES[name],
    category: categoryOf(name),
    type: 'Route',
    generatePom: true,
    dependencies: [
      'camel:opentelemetry2',
      'camel:micrometer',
      'mvn:io.quarkus:quarkus-micrometer-opentelemetry',
      'mvn:io.quarkus:quarkus-logging-json',
      'camel:observability-services',
      'mvn:io.quarkus:quarkus-container-image-jib',
      ...dependencies,
    ],
    defaultProperties: { 'quarkus.otel.metrics.enabled': 'true' },
  }, null, 2) + '\n';
}

const POSTGRES = [['io.quarkus', 'quarkus-jdbc-postgresql'], ['io.quarkus', 'quarkus-flyway'], ['org.flywaydb', 'flyway-database-postgresql']];
const SNOWFLAKE = [['io.quarkus', 'quarkus-agroal'], ['net.snowflake', 'snowflake-jdbc', '3.28.0']];
const SNOWFLAKE_DECLARED = ['mvn:io.quarkus:quarkus-agroal', 'mvn:net.snowflake:snowflake-jdbc:3.28.0'];
const POSTGRES_DECLARED = ['mvn:io.quarkus:quarkus-jdbc-postgresql', 'mvn:io.quarkus:quarkus-flyway', 'mvn:org.flywaydb:flyway-database-postgresql'];

const PROJECTS = {
  'blank': {
    components: [],
    declared: [],
  },
  'rest-to-https': {
    components: ['rest', 'platform-http', 'direct', 'http', 'jsonata', 'microprofile-fault-tolerance'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:http', 'camel:microprofile-fault-tolerance'],
  },
  'timer-http-to-kafka': {
    components: ['timer', 'http', 'kafka', 'jsonpath', 'jackson'],
    declared: ['camel:http', 'camel:jsonpath'],
  },
  'csv-to-database': {
    components: ['file', 'csv', 'jackson', 'jsonata', 'sql'],
    extra: [['io.quarkus', 'quarkus-jdbc-postgresql'], ['io.quarkus', 'quarkus-flyway'], ['org.flywaydb', 'flyway-database-postgresql']],
    declared: ['mvn:io.quarkus:quarkus-jdbc-postgresql', 'mvn:io.quarkus:quarkus-flyway', 'mvn:org.flywaydb:flyway-database-postgresql'],
  },
  'kafka-to-https': {
    components: ['kafka', 'http', 'direct'],
    declared: ['camel:http'],
  },
  'sftp-to-sftp': {
    components: ['ftp', 'direct'],
    declared: ['camel:ftp'],
  },
  'cdc-postgres-to-kafka': {
    components: ['debezium-postgres', 'kafka', 'jackson', 'direct'],
    declared: ['camel:jackson'],
  },
  'partner-files-s3': {
    components: ['aws2-s3', 'csv', 'jackson', 'jsonata', 'jsonpath', 'direct'],
    declared: ['camel:jackson', 'camel:jsonpath'],
  },
  'price-aggregator-api': {
    components: ['rest', 'platform-http', 'direct', 'http', 'jsonata', 'jsonpath', 'jackson'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:http', 'camel:jsonpath', 'camel:jackson'],
  },
  'soap-to-rest-facade': {
    components: ['rest', 'platform-http', 'direct', 'http', 'xpath', 'xslt-saxon', 'jackson'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:http', 'camel:xpath', 'camel:jackson'],
  },
  'lead-capture-api': {
    components: ['rest', 'platform-http', 'direct', 'http', 'json-validator', 'jsonata', 'jsonpath', 'jackson'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:http', 'camel:jsonpath', 'camel:jackson'],
  },
  'contacts-db-to-crm': {
    components: ['timer', 'sql', 'direct', 'http', 'jsonata', 'jsonpath', 'jackson'],
    extra: POSTGRES,
    declared: ['camel:http', 'camel:jsonpath', 'camel:jackson', ...POSTGRES_DECLARED],
  },
  'crm-webhook-to-kafka': {
    components: ['rest', 'platform-http', 'direct', 'json-validator', 'jsonpath', 'kafka', 'bean'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:jsonpath', 'camel:bean'],
  },
  'deal-won-to-erp': {
    components: ['kafka', 'direct', 'http', 'jsonata', 'jsonpath', 'jackson'],
    declared: ['camel:http', 'camel:jsonpath', 'camel:jackson'],
  },
  'crm-export-to-s3': {
    components: ['quartz', 'direct', 'http', 'jsonata', 'jsonpath', 'jackson', 'aws2-s3'],
    declared: ['camel:http', 'camel:jsonpath', 'camel:jackson'],
  },
  'ubl-invoice-to-erp': {
    components: ['rest', 'platform-http', 'direct', 'validator', 'xpath', 'xslt-saxon', 'http', 'jackson', 'jsonpath', 'bean'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:validator', 'camel:xpath', 'camel:xslt-saxon', 'camel:http', 'camel:jsonpath', 'camel:jackson'],
  },
  'large-xml-feed-to-kafka': {
    components: ['file', 'stax', 'xml-jaxp', 'jacksonxml', 'jackson', 'jsonata', 'jsonpath', 'kafka', 'direct'],
    declared: ['camel:file', 'camel:stax', 'camel:jacksonxml', 'camel:jsonata', 'camel:jsonpath', 'camel:kafka'],
  },
  'payment-file-iso20022': {
    components: ['kafka', 'direct', 'jsonpath', 'jackson', 'jsonata', 'xj', 'xslt-saxon', 'validator', 'ftp'],
    declared: ['camel:kafka', 'camel:jsonpath', 'camel:jsonata', 'camel:xj', 'camel:validator', 'camel:ftp'],
  },
  'xml-content-router': {
    components: ['kafka', 'direct', 'xpath', 'xslt-saxon', 'xml-jaxp'],
    declared: ['camel:kafka', 'camel:xpath', 'camel:xslt-saxon'],
  },
  'canonical-order-hub': {
    components: ['rest', 'platform-http', 'direct', 'jsonata', 'json-validator', 'jsonpath', 'jackson', 'kafka'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:jsonata', 'camel:json-validator', 'camel:jsonpath', 'camel:jackson', 'camel:kafka'],
  },
  'salesforce-cdc-to-kafka': {
    components: ['salesforce', 'direct', 'jsonpath', 'jackson', 'jsonata', 'kafka', 'file'],
    declared: ['camel:salesforce', 'camel:jsonpath', 'camel:jsonata', 'camel:kafka', 'camel:file'],
  },
  'erp-to-salesforce-bulk-upsert': {
    components: ['quartz', 'sql', 'csv', 'direct', 'jsonpath', 'jackson', 'salesforce'],
    extra: POSTGRES,
    declared: ['camel:quartz', 'camel:sql', 'camel:csv', 'camel:jsonpath', 'camel:salesforce', ...POSTGRES_DECLARED],
  },
  'as2-inbound-edi-to-kafka': {
    components: ['as2', 'direct', 'kafka', 'bean', 'groovy', 'jsonata', 'jsonpath', 'jackson'],
    declared: ['camel:as2', 'camel:kafka', 'camel:bean', 'camel:groovy', 'camel:jsonata'],
  },
  'kafka-to-as2-outbound': {
    components: ['as2', 'direct', 'kafka', 'bean', 'groovy', 'jsonata', 'jsonpath', 'jackson'],
    declared: ['camel:as2', 'camel:kafka', 'camel:bean', 'camel:groovy', 'camel:jsonata'],
  },
  'directory-lookup-api': {
    components: ['rest', 'platform-http', 'direct', 'ldap', 'jackson', 'jsonata', 'jsonpath', 'groovy'],
    declared: ['camel:rest', 'camel:platform-http', 'camel:ldap', 'camel:jackson', 'camel:jsonata', 'camel:jsonpath', 'camel:groovy'],
  },
  'hr-to-ldap-provisioning': {
    components: ['kafka', 'direct', 'ldap', 'ldif', 'jsonata', 'jsonpath', 'jackson', 'groovy'],
    extra: [['org.apache.directory.api', 'api-ldap-net-mina', '2.1.5'], ['org.apache.directory.api', 'api-ldap-codec-standalone', '2.1.5']],
    declared: ['camel:kafka', 'camel:ldap', 'camel:ldif', 'camel:jsonata', 'camel:jsonpath', 'camel:groovy', 'mvn:org.apache.directory.api:api-ldap-net-mina:2.1.5', 'mvn:org.apache.directory.api:api-ldap-codec-standalone:2.1.5'],
  },
  'kafka-to-snowflake': {
    components: ['kafka', 'direct', 'sql', 'jsonpath', 'jackson', 'groovy'],
    extra: SNOWFLAKE,
    declared: ['camel:kafka', 'camel:sql', 'camel:groovy', ...SNOWFLAKE_DECLARED],
  },
  'snowflake-to-salesforce': {
    components: ['quartz', 'sql', 'csv', 'direct', 'jsonpath', 'jackson', 'salesforce'],
    extra: SNOWFLAKE,
    declared: ['camel:quartz', 'camel:sql', 'camel:csv', 'camel:jsonpath', 'camel:salesforce', ...SNOWFLAKE_DECLARED],
  },
  'order-intake-api': {
    components: ['rest', 'rest-openapi', 'platform-http', 'direct', 'json-validator', 'sql', 'kafka', 'jackson', 'jsonpath'],
    extra: POSTGRES,
    declared: ['camel:rest', 'camel:rest-openapi', 'camel:platform-http', 'camel:jsonpath', 'camel:jackson', ...POSTGRES_DECLARED],
  },
};

module.exports = { PROJECTS, TITLES, CATEGORIES };

if (require.main === module) {
  for (const [name, { components, extra = [], declared }] of Object.entries(PROJECTS)) {
    const dir = path.join(__dirname, name);
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'pom.xml'), pom(name, components, extra));
    fs.writeFileSync(path.join(dir, '.camel.json'), camelJson(name, declared));
    fs.writeFileSync(path.join(dir, '.gitignore'), 'target/\n*.log\n');
    console.log('written', name);
  }
}
